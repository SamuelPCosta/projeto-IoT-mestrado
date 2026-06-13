import cv2  # type: ignore
import numpy as np  # type: ignore
import json
import os
import funcoesComuns as func
import monitorar as m

ESPACO_VAGAS = 10
ARQUIVO_BANCO = 'setores.json'
NOME_JANELA = "Cadastro/Exclusao via Interface"

def putTextOpenCV(imagem, texto, posicao, tamanho_fonte=1.3, cor=(35, 35, 35), espessura=3):
    """Renderiza com a fonte nativa do OpenCV em tamanho grande e sem acentos"""
    cv2.putText(
        imagem, 
        texto, 
        posicao, 
        cv2.FONT_HERSHEY_SIMPLEX, 
        tamanho_fonte, 
        cor, 
        espessura, 
        cv2.LINE_AA
    )
    return imagem

def addFaixa(exibicao):
    # Altura reduzida para 350px para otimizar o espaco do cabecalho
    return cv2.rectangle(exibicao, (0, 0), (1920, 350), (200, 200, 200), -1)

def capturar_input_teclado(imagem_base, mensagem_instrucao):
    string_input = ""
    configurar_janela_fullscreen(NOME_JANELA)
    
    while True:
        tela = imagem_base.copy()
        addFaixa(tela)
        
        # Inputs ajustados para a nova altura de cabecalho
        putTextOpenCV(tela, f"{mensagem_instrucao}:", (40, 70), tamanho_fonte=1.5, cor=(0, 0, 0), espessura=4)
        putTextOpenCV(tela, f">  {string_input}_", (40, 200), tamanho_fonte=1.6, cor=(200, 50, 0), espessura=4)
        
        cv2.imshow(NOME_JANELA, tela)
        
        key = cv2.waitKey(0) & 0xFF
        if key == 13: # ENTER
            break
        elif key == 27: # ESC
            return None
        elif key == 8 or key == 255: # Backspace
            string_input = string_input[:-1]
        elif 48 <= key <= 57 or 65 <= key <= 90 or 97 <= key <= 122 or key == 32 or key in [ord('.'), ord('/'), ord('_'), ord('-')]: 
            string_input += chr(key)
            
    return string_input.strip()

def configurar_janela_fullscreen(nome_janela):
    cv2.namedWindow(nome_janela, cv2.WINDOW_NORMAL)
    cv2.setWindowProperty(nome_janela, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

def cadastrar_faixa_vagas(image, args):
    coordenadas_totais = []
    output_img = image.copy()
    
    configurar_janela_fullscreen(NOME_JANELA)
    img_direcao = image.copy()
    addFaixa(img_direcao)
    
    # Menu de direcoes reposicionado na nova faixa
    putTextOpenCV(img_direcao, f"Defina a direcao de '{args['setor']}':", (40, 60), tamanho_fonte=1.5, cor=(0, 0, 0), espessura=4)
    putTextOpenCV(img_direcao, "[1] Em frente (up)", (60, 130), tamanho_fonte=1.2, espessura=3)
    putTextOpenCV(img_direcao, "[2] Esquerda (left)", (60, 200), tamanho_fonte=1.2, espessura=3)
    putTextOpenCV(img_direcao, "[3] Direita (right)", (60, 270), tamanho_fonte=1.2, espessura=3)
    
    cv2.imshow(NOME_JANELA, img_direcao)
    
    opcao_direcao = "1"
    while True:
        key = cv2.waitKey(0) & 0xFF
        if key in [ord('1'), ord('2'), ord('3')]:
            opcao_direcao = chr(key)
            break
        elif key == 27:
            return None, None
            
    if opcao_direcao == "2":
        direcao = "left"
    elif opcao_direcao == "3":
        direcao = "right"
    else:
        direcao = "up"

    loop_cadastro = True
    while loop_cadastro:
        exibicao = output_img.copy()
        addFaixa(exibicao)
        exibicao = cv2.addWeighted(exibicao, 0.7, image, 0.3, 0)
        
        # Instrucoes do mouse reposicionadas
        putTextOpenCV(exibicao, "INSTRUCAO:", (40, 60), tamanho_fonte=1.5, cor=(0, 0, 0), espessura=4)
        putTextOpenCV(exibicao, "1. Delimite a faixa das vagas usando o mouse", (60, 130), tamanho_fonte=1.3, espessura=3)
        putTextOpenCV(exibicao, "2. Pressione [ENTER] para confirmar a area", (60, 200), tamanho_fonte=1.3, espessura=3)

        selecao = cv2.selectROI(NOME_JANELA, exibicao, False)
        
        x_inicial = int(selecao[0])
        y_inicial = int(selecao[1])
        largura_total = int(selecao[2])
        altura = int(selecao[3])

        if largura_total == 0 or altura == 0:
            continue

        res_vagas = capturar_input_teclado(output_img, "Quantas vagas na faixa selecionada?")
        if res_vagas is None or not res_vagas.isdigit():
            continue
        qtd_vagas = int(res_vagas)

        largura_vaga_float = largura_total / qtd_vagas

        for i in range(qtd_vagas):
            x1_bruto = x_inicial + (i * largura_vaga_float)
            x2_bruto = x1_bruto + largura_vaga_float
            
            x1_vaga = int(x1_bruto + (ESPACO_VAGAS / 2))
            x2_vaga = int(x2_bruto - (ESPACO_VAGAS / 2))
            y1_vaga = y_inicial
            y2_vaga = y_inicial + altura

            if x2_vaga > x1_vaga:
                coordenadas_totais.append([x1_vaga, y1_vaga, x2_vaga, y2_vaga])
                cv2.rectangle(output_img, (x1_vaga, y1_vaga), (x2_vaga, y2_vaga), (255, 0, 0), 2)

        img_pergunta = output_img.copy()
        addFaixa(img_pergunta)
        
        putTextOpenCV(img_pergunta, "Deseja delimitar mais uma faixa?", (40, 60), tamanho_fonte=1.5, cor=(0, 0, 0), espessura=4)
        putTextOpenCV(img_pergunta, "[1] Sim", (60, 130), tamanho_fonte=1.3, espessura=3)
        putTextOpenCV(img_pergunta, "[2] Nao e Salvar", (60, 200), tamanho_fonte=1.3, espessura=3)
        
        cv2.imshow(NOME_JANELA, img_pergunta)
        
        while True:
            key_cont = cv2.waitKey(0) & 0xFF
            if key_cont == ord('1'):
                break
            elif key_cont == ord('2') or key_cont == 13:
                loop_cadastro = False
                break

    exibicao = output_img.copy()
    addFaixa(exibicao)
    
    putTextOpenCV(exibicao, f"Setor '{args['setor']}' concluido!", (40, 60), tamanho_fonte=1.5, cor=(0, 0, 0), espessura=4)
    putTextOpenCV(exibicao, "[ENTER] Confirmar e Salvar", (60, 130), tamanho_fonte=1.3, espessura=3)
    putTextOpenCV(exibicao, "[R] Cancelar e Refazer tudo", (60, 200), tamanho_fonte=1.3, cor=(0, 0, 180), espessura=3)
    
    cv2.imshow(NOME_JANELA, exibicao)

    return coordenadas_totais, direcao


def addSector(args):
    tela_interacao = np.zeros((1080, 1920, 3), dtype="uint8")
    tela_interacao[:] = (240, 240, 240)
    
    caminho_video = capturar_input_teclado(tela_interacao, "Digite o caminho do video (ex: video.mp4)")
    if not caminho_video:
        cv2.destroyAllWindows()
        return
        
    nome_setor = capturar_input_teclado(tela_interacao, "Digite o nome do setor")
    if not nome_setor:
        cv2.destroyAllWindows()
        return

    args['video'] = caminho_video
    args['setor'] = nome_setor

    camera = cv2.VideoCapture(args["video"])
    if args.get("video", None) is not None:
        (grabbed, frame) = camera.read()
        if not grabbed:
            print("Erro ao abrir o video.")
            exit(0)
        image = frame
    else:
        exit(0)

    image = cv2.resize(image, (1920, 1080))
    
    configurar_janela_fullscreen(NOME_JANELA)
    coordenadas, direcao = cadastrar_faixa_vagas(image, args)
    if coordenadas is None:
        cv2.destroyAllWindows()
        return

    key = cv2.waitKey(0) & 0xFF
    if key == 13:
        banco_dados = []
        if os.path.exists(ARQUIVO_BANCO):
            try:
                with open(ARQUIVO_BANCO, 'r') as f:
                    banco_dados = json.load(f)
            except:
                pass

        id_setor = len(banco_dados) + 1
        novo_setor = {
            "id": str(id_setor),
            "video": args['video'],
            "nomeSetor": args['setor'],
            "direcao": direcao,
            "coordenadas": coordenadas
        }
        banco_dados.append(novo_setor)

        with open(ARQUIVO_BANCO, 'w') as f:
            json.dump(banco_dados, f, indent=4)
            
        print(f"Setor {args['setor']} ({direcao}) cadastrado com sucesso no JSON!")
        
    elif key == ord('r') or key == ord('R'):
        addSector(args)
        return
    else:
        cv2.destroyAllWindows()
        exit(0)

    exibicao = image.copy()
    addFaixa(exibicao)
    
    putTextOpenCV(exibicao, f"Setor {args['setor']} pronto para rodar:", (40, 60), tamanho_fonte=1.5, cor=(0, 0, 0), espessura=4)
    putTextOpenCV(exibicao, "[ENTER] Comecar a monitorar agora", (60, 130), tamanho_fonte=1.3, espessura=3)
    putTextOpenCV(exibicao, "[ESC] Fechar e Sair", (60, 200), tamanho_fonte=1.3, cor=(0, 0, 180), espessura=3)
    
    cv2.imshow(NOME_JANELA, exibicao)
    
    key = cv2.waitKey(0) & 0xFF
    cv2.destroyAllWindows()
    
    if key == 13:
        m.monitor(args)
    else:
        exit(0)


def delete():
    if not os.path.exists(ARQUIVO_BANCO):
        exit(0)

    try:
        with open(ARQUIVO_BANCO, 'r') as f:
            banco_dados = json.load(f)
    except Exception as e:
        exit(0)

    tela_lista = np.zeros((1080, 1920, 3), dtype="uint8")
    tela_lista[:] = (240, 240, 240)
    
    # Posicionado logo abaixo do cabecalho cinza reduzido de 350px (y=400)
    putTextOpenCV(tela_lista, "LISTA DE SETORES CADASTRADOS:", (50, 400), tamanho_fonte=1.5, cor=(0, 0, 0), espessura=4)
    
    linha_y = 470
    for s in banco_dados:
        item_texto = f"ID: {s['id']} | Setor: {s['nomeSetor']} ({s['direcao']}) - Vagas: {len(s['coordenadas'])}"
        putTextOpenCV(tela_lista, item_texto, (60, linha_y), tamanho_fonte=1.3, cor=(50, 50, 50), espessura=3)
        linha_y += 65

    configurar_janela_fullscreen(NOME_JANELA)
    setor_id = capturar_input_teclado(tela_lista, "Informe a ID do setor a ser excluido")
    
    if setor_id is None:
        cv2.destroyAllWindows()
        return

    novo_banco = [s for s in banco_dados if s['id'] != setor_id]

    if len(novo_banco) == len(banco_dados):
        tela_erro = tela_lista.copy()
        addFaixa(tela_erro)
        putTextOpenCV(tela_erro, "ERRO:", (40, 60), tamanho_fonte=1.5, cor=(0, 0, 200), espessura=4)
        putTextOpenCV(tela_erro, "ID nao encontrada! Pressione qualquer tecla para fechar.", (60, 130), tamanho_fonte=1.3, espessura=3)
        cv2.imshow(NOME_JANELA, tela_erro)
        cv2.waitKey(0)
        cv2.destroyAllWindows()
        exit(0)

    for idx, s in enumerate(novo_banco):
        s['id'] = str(idx + 1)

    with open(ARQUIVO_BANCO, 'w') as f:
        json.dump(novo_banco, f, indent=4)
        
    tela_sucesso = np.zeros((1080, 1920, 3), dtype="uint8")
    tela_sucesso[:] = (240, 240, 240)
    
    putTextOpenCV(tela_sucesso, "SUCESSO!", (50, 400), tamanho_fonte=1.6, cor=(0, 150, 0), espessura=4)
    putTextOpenCV(tela_sucesso, f"Setor ID {setor_id} foi excluido.", (50, 490), tamanho_fonte=1.3, espessura=3)
    putTextOpenCV(tela_sucesso, "Pressione qualquer tecla para fechar.", (50, 570), tamanho_fonte=1.3, cor=(100, 100, 100), espessura=3)
    
    cv2.imshow(NOME_JANELA, tela_sucesso)
    cv2.waitKey(0)
    cv2.destroyAllWindows()