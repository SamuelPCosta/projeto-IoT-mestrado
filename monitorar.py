# USAGE
# python vagas.py -v video [-s nome_do_setor] [-l 1]

import cv2  # type: ignore
import numpy as np  # type: ignore
import funcoesComuns as func
import access
import os
import time
from datetime import datetime
from Adafruit_IO import Client # type: ignore

clientREST = Client(username=access.USERNAME, key=access.KEY)

# VARIÁVEL DE AJUSTE FINO (SENSIBILIDADE DA VALIDAÇÃO ESTATÍSTICA)
LIMIAR_VARIANCIA = 450.0 

# Controle de intervalo para o plano básico do Adafruit IO
ADAFRUIT_SEND_INTERVAL = 10

def listarCoordenadas(string, separador1, separador2):
    lista = []
    for vaga in string.split(separador1):
        if not vaga.strip():
            continue
        li = list(map(int, vaga.split(separador2)))
        lista.append(li)
    return lista

def grid(lista):
    return cv2.vconcat([cv2.hconcat(im_list_h) for im_list_h in lista])

def monitor(args):
    setores = []
    fps_video = 30
    
    try:
        file = open('setores.txt', 'r+')
        for l in file:
            if not l.strip():
                continue
            setor = {}
            setor['id'] = l.split(';')[0]
            
            cap = cv2.VideoCapture(l.split(';')[1])
            setor['camera'] = cap
            
            if cap.isOpened():
                video_fps = cap.get(cv2.CAP_PROP_FPS)
                if video_fps > 0:
                    fps_video = video_fps
                    
            setor['nomeSetor'] = l.split(';')[2]
            setor['direcao'] = l.split(';')[3].strip()
            
            coordenadas = l.split(';')[4] 
            coordenadas = coordenadas[0:len(coordenadas)-1] 
            setor['coordenadas'] = listarCoordenadas(coordenadas, ':', ',')
            setor['grabbed'] = True
            setor['frame'] = None
            setor['isVideo'] = False
            setor['estado'] = True
            setor['vagasOcupadas'] = 0
            setor['mudou_estado'] = False 
            setores.append(setor)
        file.close()
    except Exception as e:
        print(f"Erro na leitura do arquivo setores.txt: {e}")
        exit(0)

    frame_delay = int(1000 / fps_video)

    data = datetime.now().strftime("%d-%m-%Y")
    log = None
    if args["log"] == 1:
        try:
            if not os.path.exists('logs'):
                os.makedirs('logs')
            log = open("logs/log_"+data+'.txt', 'w')
        except:
            print("Impossivel criar log!")

    camerasAtivas = len(setores)
    ultimoEnvio = 0
    ultima_porcentagem = -1
    ultima_direcao_enviada = ""
    ultima_string_log = ""
    ultimo_dado_quantidade = ""
    
    contador_giro = 0
    registro_pico_porcentagem = -1.0
    horario_pico_string = "Sem registros"
    vagas_estacionadas = {} 
    tempos_totais_permanencia = []

    while True:
        start_time = time.time()
        # Modificado para capturar o horário sem exibir os segundos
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
        
        for setor in setores:
            # Processa o frame apenas se o vídeo ainda estiver ativo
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
                    else:
                        cv2.rectangle(camera, (x, y), (w, h), (0, 255, 0), 4)
                        if chave_vaga in vagas_estacionadas:
                            tempo_gasto = time.time() - vagas_estacionadas[chave_vaga]
                            tempos_totais_permanencia.append(tempo_gasto / 60.0)
                            del vagas_estacionadas[chave_vaga]
                            contador_giro += 1

                totalVagasOcupadas += ocupadas
                vagas_str = f"{ocupadas}/{total_vagas_setor}"
                porcentagem_setor = (ocupadas / total_vagas_setor) * 100 if total_vagas_setor > 0 else 0

                vagas_livres_setor = total_vagas_setor - ocupadas
                if vagas_livres_setor > max_vagas_livres:
                    max_vagas_livres = vagas_livres_setor
                    melhor_setor_direcao = setor['direcao']

                if ocupadas != setor['vagasOcupadas']:
                    if ocupadas > setor['vagasOcupadas']:
                        contador_giro += abs(ocupadas - setor['vagasOcupadas'])
                    setor['mudou_estado'] = True
                    qualquer_mudanca = True

                # Guarda dados do setor para ordenação posterior por ocupação descrescente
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
                            acao = f"{veiculos} veiculo(s) saiu(ram) do setor"
                        else:
                            acao = f"{veiculos} veiculo(s) entrou(ram) no setor"
                        
                        setor['vagasOcupadas'] = ocupadas
                        
                        if log is not None:
                            try:
                                log.write(acao + ' ' + setor['nomeSetor'] + " em " + data + " - [" + vagas_str + "]\n")
                                log.flush()
                            except:
                                print("Erro local: Falha ao escrever no arquivo txt.")
                            
                saida.append(camera)
            else:
                # Se o setor caiu, injeta o aviso de erro mantendo a contagem de vagas do arquivo intacta
                total_vagas_inativas = len(setor['coordenadas'])
                totalVagas += total_vagas_inativas
                
                lista_ordenacao_setores.append({
                    'nome': setor['nomeSetor'],
                    'pct': -1.0, # Joga setores caídos para o fim da lista de ocupação
                    'txt': f"{setor['nomeSetor']}: Transmissão interrompida"
                })

        string_direcao_final = f"arrow-circle-{melhor_setor_direcao}"

        # Envio estruturado para o Adafruit IO baseado na janela de tempo E mudança de estado
        if totalVagas > 0:
            porcentagem = round((totalVagasOcupadas / totalVagas) * 100, 1)
            dado_quantidade_string = f"{totalVagasOcupadas}/{totalVagas}"
            
            if porcentagem > registro_pico_porcentagem:
                registro_pico_porcentagem = porcentagem
                horario_pico_string = f"{horario_sem_segundos} — {porcentagem}%"
            
            media_tempo_minutos = 0.0
            if len(tempos_totais_permanencia) > 0:
                media_tempo_minutos = round(sum(tempos_totais_permanencia) / len(tempos_totais_permanencia), 1)

            # Ordenação dos logs originais por linha para manter o arquivo correto
            lista_ordenacao_setores.sort(key=lambda item: item['pct'], reverse=True)
            log_consolidado_todos_setores = "\n".join([item['txt'] for item in lista_ordenacao_setores])

            # Descobre o nome do setor que possui o maior número de vagas livres no momento
            nome_setor_mais_vago = "Nenhum"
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
                        # CADENCIAMENTO ANTI-THROTTLING (1 feed por segundo)
                        clientREST.send('tem-vaga-ali.ocupacao', porcentagem)
                        ultima_porcentagem = porcentagem
                        time.sleep(1.2)
                        
                        clientREST.send('tem-vaga-ali.direction', string_direcao_final)
                        ultima_direcao_enviada = string_direcao_final
                        time.sleep(1.2)
                        
                        clientREST.send('tem-vaga-ali.contador', contador_giro)
                        time.sleep(1.2)
                        
                        clientREST.send('tem-vaga-ali.pico', horario_pico_string)
                        time.sleep(1.2)
                        
                        clientREST.send('tem-vaga-ali.tempo-medio', media_tempo_minutos)
                        time.sleep(1.2)
                        
                        clientREST.send('tem-vaga-ali.quantidade', dado_quantidade_string)
                        ultimo_dado_quantidade = dado_quantidade_string
                        time.sleep(1.2)
                        
                        # NOVO FEED: Envia o nome limpo do setor mais disponível do momento
                        clientREST.send('tem-vaga-ali.setor-mais-vago', nome_setor_mais_vago)
                        time.sleep(1.2)
                        
                        if log_consolidado_todos_setores != ultima_string_log:
                            clientREST.send('tem-vaga-ali.log', log_consolidado_todos_setores)
                            ultima_string_log = log_consolidado_todos_setores
                                
                    except Exception as e:
                        print(f"Aviso Adafruit IO: Conexão retida para evitar estouro.")
                
                for s_obj in setores:
                    s_obj['mudou_estado'] = False

        if disabled_all_streams := (camerasAtivas == 0):
            if log is not None:
                log.close()
            exit(0)

        if len(saida) > 0:
            if len(saida) == 1:
                out = saida[0]
            else:
                n = 2
                total = 0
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

            nomeJanela = "Monitoramento"
            cv2.namedWindow(nomeJanela, cv2.WND_PROP_FULLSCREEN)
            cv2.setWindowProperty(nomeJanela, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
            cv2.imshow(nomeJanela, out)

        elapsed_time = (time.time() - start_time) * 1000
        delay_atual = max(1, int(frame_delay - elapsed_time))

        key = cv2.waitKey(delay_atual) & 0xFF
        if key == ord("q") or key == 27:
            cv2.destroyAllWindows()
            if log is not None:
                log.close()
            break