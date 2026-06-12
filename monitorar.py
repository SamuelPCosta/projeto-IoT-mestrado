# USAGE
# python vagas.py -v video [-s nome_do_setor] [-l 1]

import cv2  # type: ignore
import numpy as np  # type: ignore
import json
import os
import csv
import time
from datetime import datetime
import funcoesComuns as func
import access
from Adafruit_IO import Client # type: ignore

clientREST = Client(username=access.USERNAME, key=access.KEY)

# VARIÁVEL DE AJUSTE FINO (SENSIBILIDADE DA VALIDAÇÃO ESTATÍSTICA)
LIMIAR_VARIANCIA = 450.0 

# Controle de intervalo para o plano básico do Adafruit IO
ADAFRUIT_SEND_INTERVAL = 5
ARQUIVO_BANCO = 'setores.json'

def grid(lista):
    return cv2.vconcat([cv2.hconcat(im_list_h) for im_list_h in lista])

def monitor(args):
    setores = []
    fps_video = 30
    
    if not os.path.exists(ARQUIVO_BANCO):
        print("Arquivo JSON de configuração de setores não encontrado!")
        exit(0)
        
    try:
        with open(ARQUIVO_BANCO, 'r') as f:
            dados_json = json.load(f)
            
        for s_json in dados_json:
            setor = {}
            setor['id'] = s_json['id']
            
            cap = cv2.VideoCapture(s_json['video'], cv2.CAP_FFMPEG)
            setor['camera'] = cap
                    
            setor['nomeSetor'] = s_json['nomeSetor']
            setor['direcao'] = s_json['direcao'].strip()
            setor['coordenadas'] = s_json['coordenadas']
            setor['grabbed'] = True
            setor['frame'] = None
            setor['isVideo'] = False
            setor['estado'] = True
            setor['vagasOcupadas'] = 0
            setor['mudou_estado'] = False 
            setores.append(setor)
    except Exception as e:
        print(f"Erro na leitura e processamento da estrutura JSON: {e}")
        exit(0)

    frame_delay = int(1000 / fps_video)

    data_atual = datetime.now().strftime("%d-%m-%Y")
    log_file = None
    csv_writer = None
    
    if args["log"] == 1:
        try:
            if not os.path.exists('logs'):
                os.makedirs('logs')
                
            caminho_csv = f"logs/log_{data_atual}.csv"
            # Verifica a necessidade de criar a linha de cabeçalho
            arquivo_novo = not os.path.exists(caminho_csv)
            
            log_file = open(caminho_csv, 'a', newline='', encoding='utf-8')
            csv_writer = csv.writer(log_file, delimiter=';')
            
            if arquivo_novo:
                csv_writer.writerow(['Data/Hora', 'Acao', 'Setor', 'Ocupacao'])
                log_file.flush()
        except Exception as err:
            print(f"Impossivel criar ou abrir o arquivo log CSV: {err}")

    camerasAtivas = len(setores)
    ultimoEnvio = 0
    ultima_porcentagem = -1
    ultima_direcao_enviada = ""
    ultima_string_log = ""
    ultimo_dado_quantidade = ""
    ultima_captura_b64 = ""
    
    contador_giro = 0
    registro_pico_porcentagem = -1.0
    horario_pico_string = "Sem registros"
    vagas_estacionadas = {} 
    tempos_totais_permanencia = []

    while True:
        start_time = time.time()
        out = None
        
        horario_sem_segundos = datetime.now().strftime("%H:%M")
        data = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        frameSize = func.getFrameSize()
        saida = []
        
        totalVagas = 0
        totalVagasOcupadas = 0
        lista_ordenacao_setores = []
        qualquer_mudanca = False
        
        melhor_setor_direcao = "up"
        max_vagas_livres = -1
        
        # 1. PROCESSAMENTO DE FRAMES E DETECÇÃO DE VAGAS
        for setor in setores:
            if setor['estado']:
                (setor['grabbed'], setor['frame']) = setor['camera'].read()
                if not setor['grabbed']:
                    setor['estado'] = False
                    camerasAtivas -= 1
            
            if setor['estado'] and setor['frame'] is not None:
                setor['isVideo'] = True
                camera = cv2.resize(setor['frame'], frameSize)
                gray = cv2.cvtColor(camera, cv2.COLOR_BGR2GRAY)
                
                height = frameSize[1]
                width = frameSize[0]
                cv2.rectangle(camera, (-2, -2), (width-1, height-1), (0, 0, 0), 2)
                ocupadas = 0
                
                total_vagas_setor = len(setor['coordenadas'])
                totalVagas += total_vagas_setor
                
                for idx, (x, y, w, h) in enumerate(setor['coordenadas']):
                    vaga_crop = gray[y:h, x:w]
                    
                    if vaga_crop.size > 0:
                        vaga_suave = cv2.GaussianBlur(vaga_crop, (5, 5), 0)
                        _, desvio_padrao = cv2.meanStdDev(vaga_suave)
                        variancia = desvio_padrao[0][0] ** 2
                        vaga_ocupada = variancia > LIMIAR_VARIANCIA
                    else:
                        vaga_ocupada = False
                    
                    chave_vaga = (setor['id'], idx)
                    
                    if vaga_ocupada:
                        ocupadas += 1
                        cv2.rectangle(camera, (x, y), (w, h), (0, 0, 255), 4)
                        
                        if chave_vaga not in vagas_estacionadas:
                            vagas_estacionadas[chave_vaga] = time.time()
                            contador_giro += 1 
                    else:
                        cv2.rectangle(camera, (x, y), (w, h), (0, 255, 0), 4)
                        
                        if chave_vaga in vagas_estacionadas:
                            tempo_gasto = time.time() - vagas_estacionadas[chave_vaga]
                            tempos_totais_permanencia.append(tempo_gasto / 60.0)
                            del vagas_estacionadas[chave_vaga]

                totalVagasOcupadas += ocupadas
                vagas_str = f"{ocupadas}/{total_vagas_setor}"
                porcentagem_setor = (ocupadas / total_vagas_setor) * 100 if total_vagas_setor > 0 else 0

                vagas_livres_setor = total_vagas_setor - ocupadas
                if vagas_livres_setor > max_vagas_livres:
                    max_vagas_livres = vagas_livres_setor
                    melhor_setor_direcao = setor['direcao']

                if ocupadas != setor['vagasOcupadas']:
                    setor['mudou_estado'] = True
                    qualquer_mudanca = True

                lista_ordenacao_setores.append({
                    'nome': setor['nomeSetor'],
                    'pct': porcentagem_setor,
                    'txt': f"{setor['nomeSetor']}: {vagas_str}"
                })

                titulo = "#"+setor['id']+" "+setor['nomeSetor']
                cv2.rectangle(camera, (0, 0), (len(titulo)*18+20, 55), (255, 255, 255), -1)
                cv2.rectangle(camera, (width-len(vagas_str)*18-50, 0), (width-4, 55), (255, 255, 255), -1)

                camera = cv2.putText(camera, titulo, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 1, (30, 15, 10), 2, cv2.LINE_AA)
                camera = cv2.putText(camera, vagas_str, (width-len(vagas_str)*18-30, 35), cv2.FONT_HERSHEY_SIMPLEX, 1, (30, 15, 10), 2, cv2.LINE_AA)

                if args["log"] == 1:
                    veiculos = abs(ocupadas - setor['vagasOcupadas'])
                    if veiculos != 0:
                        acao = ''
                        if setor['vagasOcupadas'] > ocupadas:
                            acao = "Saida"
                        else:
                            acao = "Entrada"
                        
                        setor['vagasOcupadas'] = ocupadas
                        
                        if log_file is not None and csv_writer is not None:
                            try:
                                # Escrita estruturada em formato CSV com delimitador ';'
                                csv_writer.writerow([data, acao, setor['nomeSetor'], vagas_str])
                                log_file.flush()
                            except:
                                print("Erro local: Falha ao gravar dados no arquivo CSV.")
                            
                saida.append(camera)
            else:
                total_vagas_inativas = len(setor['coordenadas'])
                totalVagas += total_vagas_inativas
                
                lista_ordenacao_setores.append({
                    'nome': setor['nomeSetor'],
                    'pct': -1.0, 
                    'txt': f"{setor['nomeSetor']}: Transmissão interrompida"
                })

        # 2. MONTAGEM DA IMAGEM FINAL (OUT)
        if len(saida) > 0:
            if len(saida) == 1:
                out = saida[0]
            else:
                n = 2
                tamanho = len(saida)
                while tamanho > (n ** 2):
                    n += 1
                total = (n ** 2)

                width = frameSize[0]
                height = frameSize[1]
                bg = np.zeros((height, width, 3), dtype="uint8")
                bg[:] = (180, 180, 180)
                cv2.rectangle(bg, (-2, -2), (1280-1, 720-1), (0, 0, 0), 2)
                while len(saida) < total:
                    saida.append(bg)

                listaSaida = []
                f = 0
                l = n
                for j in range(0, n):
                    listaSaida.append(saida[f:l])
                    f += n
                    l += n
                out = grid(listaSaida)
                
            out = cv2.resize(out, (1920, 1080))
            cv2.rectangle(out, (0, 1080), (300, 1040), (200, 200, 200), -1)
            out = cv2.putText(out, data, (20, 1068), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (35, 35, 35), 2, cv2.LINE_AA)

        # 3. ENVIO DOS DADOS E DA IMAGEM PARA O ADAFRUIT IO
        string_direcao_final = f"arrow-circle-{melhor_setor_direcao}"

        if totalVagas > 0:
            porcentagem = round((totalVagasOcupadas / totalVagas) * 100, 1)
            dado_quantidade_string = f"{totalVagasOcupadas}/{totalVagas}"
            
            if porcentagem > registro_pico_porcentagem:
                registro_pico_porcentagem = porcentagem
                horario_pico_string = f"{horario_sem_segundos} — {porcentagem}%"
            
            media_tempo_minutos = 0.0
            if len(tempos_totais_permanencia) > 0:
                media_tempo_minutos = round(sum(tempos_totais_permanencia) / len(tempos_totais_permanencia), 1)

            lista_ordenacao_setores.sort(key=lambda item: item['pct'], reverse=True)
            log_consolidado_todos_setores = "\n".join([item['txt'] for item in lista_ordenacao_setores])

            nome_setor_mais_vago = "-"
            maior_qtd_livres = -1
            for s_verificar in setores:
                if s_verificar['estado']:
                    livres_atual = len(s_verificar['coordenadas']) - s_verificar['vagasOcupadas']
                    if livres_atual > maior_qtd_livres:
                        maior_qtd_livres = livres_atual
                        nome_setor_mais_vago = s_verificar['nomeSetor']

            if time.time() - ultimoEnvio > 20:
                houve_alteracao_real = (
                    qualquer_mudanca or 
                    porcentagem != ultima_porcentagem or 
                    string_direcao_final != ultima_direcao_enviada or
                    log_consolidado_todos_setores != ultima_string_log or
                    dado_quantidade_string != ultimo_dado_quantidade
                )
                
                if houve_alteracao_real:
                    ultimoEnvio = time.time() 
                    
                    try:
                        clientREST.send('tem-vaga-ali.ocupacao', porcentagem)
                        ultima_porcentagem = porcentagem
                    except Exception as e: print(f"Erro feed ocupacao: {e}")
                    time.sleep(ADAFRUIT_SEND_INTERVAL)
                    
                    try:
                        clientREST.send('tem-vaga-ali.direction', string_direcao_final)
                        ultima_direcao_enviada = string_direcao_final
                    except Exception as e: print(f"Erro feed direction: {e}")
                    time.sleep(ADAFRUIT_SEND_INTERVAL)
                    
                    try:
                        clientREST.send('tem-vaga-ali.contador', contador_giro)
                    except Exception as e: print(f"Erro feed contador: {e}")
                    time.sleep(ADAFRUIT_SEND_INTERVAL)
                    
                    try:
                        clientREST.send('tem-vaga-ali.pico', horario_pico_string)
                    except Exception as e: print(f"Erro feed pico: {e}")
                    time.sleep(ADAFRUIT_SEND_INTERVAL)
                    
                    try:
                        clientREST.send('tem-vaga-ali.tempo-medio', media_tempo_minutos)
                    except Exception as e: print(f"Erro feed tempo-medio: {e}")
                    time.sleep(ADAFRUIT_SEND_INTERVAL)
                    
                    try:
                        clientREST.send('tem-vaga-ali.quantidade', dado_quantidade_string)
                        ultimo_dado_quantidade = dado_quantidade_string
                    except Exception as e: print(f"Erro feed quantidade: {e}")
                    time.sleep(ADAFRUIT_SEND_INTERVAL)
                    
                    try:
                        clientREST.send('tem-vaga-ali.setor-mais-vago', nome_setor_mais_vago)
                    except Exception as e: print(f"Erro feed setor-mais-vago: {e}")
                    time.sleep(ADAFRUIT_SEND_INTERVAL)
                    
                    if log_consolidado_todos_setores != ultima_string_log:
                        try:
                            clientREST.send('tem-vaga-ali.log', log_consolidado_todos_setores)
                            ultima_string_log = log_consolidado_todos_setores
                        except Exception as e: print(f"Erro feed log: {e}")
                        time.sleep(ADAFRUIT_SEND_INTERVAL)
                            
                    if out is not None:
                        try:
                            LIMITE_ADAFRUIT = 100000 
                            
                            if LIMITE_ADAFRUIT > 1024:
                                out_processada = cv2.resize(out, (320, 180))
                                qualidade_jpeg = 35
                            else:
                                out_cinza = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
                                out_processada = cv2.resize(out_cinza, (80, 45))
                                qualidade_jpeg = 15
                            
                            _, buffer = cv2.imencode('.jpg', out_processada, [int(cv2.IMWRITE_JPEG_QUALITY), qualidade_jpeg])
                            
                            import base64
                            captura_b64 = base64.b64encode(buffer).decode('utf-8')
                            string_payload_imagem = captura_b64
                            
                            tamanho_bytes = len(string_payload_imagem.encode('utf-8'))
                            
                            if string_payload_imagem != ultima_captura_b64:
                                if tamanho_bytes <= LIMITE_ADAFRUIT:
                                    from Adafruit_IO import Client
                                    client_imagem = Client(username=access.USERNAME, key=access.KEY)
                                    client_imagem.send('tem-vaga-ali.captura', string_payload_imagem)
                                    ultima_captura_b64 = string_payload_imagem
                                    print(f"[Sucesso] Imagem enviada com sucesso! Tamanho: {tamanho_bytes} bytes.")
                                else:
                                    print(f"[Aviso] Imagem descartada: tamanho ({tamanho_bytes} bytes) excede o limite.")
                        except Exception as e: 
                            print(f"Erro feed captura (Base64): {e}")

                for s_obj in setores:
                    s_obj['mudou_estado'] = False

        if disabled_all_streams := (camerasAtivas == 0):
            if log_file is not None:
                log_file.close()
            exit(0)

        # 4. EXIBIÇÃO LOCAL DA JANELA
        if out is not None:
            nomeJanela = "Monitoramento"
            cv2.namedWindow(nomeJanela, cv2.WND_PROP_FULLSCREEN)
            cv2.setWindowProperty(nomeJanela, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
            cv2.imshow(nomeJanela, out)

        elapsed_time = (time.time() - start_time) * 1000
        delay_atual = max(1, int(frame_delay - elapsed_time))

        key = cv2.waitKey(delay_atual) & 0xFF
        if key == ord("q") or key == 27:
            cv2.destroyAllWindows()
            if log_file is not None:
                log_file.close()
            break