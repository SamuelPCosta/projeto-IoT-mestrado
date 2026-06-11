import cv2  # type: ignore
import funcoesComuns as func
import monitorar as m

# Espaçamento entre blocos vizinhos (em pixels)
ESPACO_VAGAS = 10

def addFaixa(exibicao):
    return cv2.rectangle(exibicao, (0, 0), (1280, 40), (200, 200, 200), -1)

def addInstrucao(imagem, texto):
    return cv2.putText(imagem, texto, (20, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (35, 35, 35), 2, cv2.LINE_AA)

def cadastrar_faixa_vagas(image, args):
    func.header()
    print("[Cadastrando vagas - Modo Semiautomático por Divisão]")
    
    coordenadas_totais = []
    output_img = image.copy()
    
    print("\n" + "="*40)
    print(f"Informe a direção geral do setor '{args['setor']}':")
    print("[1] Em frente (up)")
    print("[2] Esquerda (left)")
    print("[3] Direita (right)")
    opcao_direcao = int(input("Escolha uma opção (1, 2 ou 3): "))
    
    if opcao_direcao == 2:
        direcao = "left"
    elif opcao_direcao == 3:
        direcao = "right"
    else:
        direcao = "up"
    print("="*40 + "\n")

    loop_cadastro = True
    while loop_cadastro:
        exibicao = output_img.copy()
        addFaixa(exibicao)
        exibicao = cv2.addWeighted(exibicao, 0.7, image, 0.3, 0)
        info = "Delimite a faixa das vagas e pressione [ENTER]"
        exibicao = addInstrucao(exibicao, info)

        selecao = cv2.selectROI("Delimite a faixa das vagas", exibicao, False)
        cv2.destroyWindow("Delimite a faixa das vagas")
        
        x_inicial = int(selecao[0])
        y_inicial = int(selecao[1])
        largura_total = int(selecao[2])
        altura = int(selecao[3])

        print("-" * 40)
        qtd_vagas = int(input(f"Quantas vagas existem nesta faixa selecionada? "))
        print("-" * 40)

        # OTIMIZAÇÃO GEOMÉTRICA: Mapeamento contínuo baseado em float para evitar perda por divisão inteira
        largura_vaga_float = largura_total / qtd_vagas

        for i in range(qtd_vagas):
            # Calcula os limites brutos exatos sem truncamento cumulativo
            x1_bruto = x_inicial + (i * largura_vaga_float)
            x2_bruto = x1_bruto + largura_vaga_float
            
            # Aplica o recuo de margem horizontal simetricamente
            x1_vaga = int(x1_bruto + (ESPACO_VAGAS / 2))
            x2_vaga = int(x2_bruto - (ESPACO_VAGAS / 2))
            y1_vaga = y_inicial
            y2_vaga = y_inicial + altura

            if x2_vaga > x1_vaga:
                coordenadas_totais.append(f"{x1_vaga},{y1_vaga},{x2_vaga},{y2_vaga}")
                cv2.rectangle(output_img, (x1_vaga, y1_vaga), (x2_vaga, y2_vaga), (255, 0, 0), 2)

        print("\nDeseja delimitar mais uma faixa de vagas para este mesmo setor?")
        print("[1] Sim")
        print("[2] Não (Encerrar e salvar)")
        continuar = int(input("Escolha uma opção: "))
        if continuar != 1:
            loop_cadastro = False
        print("\n")

    string_coordenadas = ":".join(coordenadas_totais) + ":"

    exibicao = output_img.copy()
    addFaixa(exibicao)
    info = f"Pressione [ENTER] para confirmar ou [R] para refazer o setor {args['setor']}"
    exibicao = addInstrucao(exibicao, info)
    cv2.imshow("Vagas Geradas", exibicao)

    return string_coordenadas, direcao


def addSector(args):
    func.header()

    camera = cv2.VideoCapture(args["video"])
    if args.get("video", None) is not None:
        (grabbed, frame) = camera.read()
        if not grabbed:
            print("Impossível prosseguir com o cadastro! - Erro na leitura do vídeo!")
            exit(0)
        image = frame
    else:
        print("Erro na leitura de arquivo! (Vídeo não encontrado)")
        exit(0)

    frameSize = func.getFrameSize()
    image = cv2.resize(image, frameSize)
    
    nomeJanela = "Vagas Geradas"
    coordenadas, direcao = cadastrar_faixa_vagas(image, args)

    key = cv2.waitKey(0)
    if key == 13:
        linhas = 0
        try:
            file = open('setores.txt', 'r')
            linhas = sum(1 for l in file)
            file.close()
        except:
            pass

        with open('setores.txt', 'a+') as file:
            id_setor = lines = linhas + 1
            file.write(f"{id_setor};{args['video']};{args['setor']};{direcao};{coordenadas}\n")
        print(f"Setor {args['setor']} ({direcao}) cadastrado com sucesso!")
        
    elif key == 114 or key == 82:
        cv2.destroyWindow(nomeJanela)
        addSector(args)
        return
    else:
        exit(0)

    exibicao = image.copy()
    addFaixa(exibicao)
    info = f"Pressione [ENTER] para começar a monitorar {args['setor']} ou [ESC] para sair"
    exibicao = addInstrucao(exibicao, info)
    cv2.imshow(nomeJanela, exibicao)
    
    key = cv2.waitKey(0)
    cv2.destroyAllWindows()
    
    if key == 13:
        m.monitor(args)
    else:
        exit(0)


def delete():
    try:
        with open('setores.txt', 'r') as file:
            print("Lista de setores:")
            linhas = 0
            for l in file:
                print(l.split(';')[0] + " - " + l.split(';')[2])
                linhas += 1
            setor = int(input("Informe a id do setor a ser excluído: "))
    except:
        print("Arquivo nao encontrado!")
        exit(0)

    with open('setores.txt', 'r') as file:
        lines = file.readlines()
        ptr = 1

        if setor > linhas:
            print("Setor não encontrado")
            exit(0)
            
        with open('setores.txt', 'w') as fw:
            for line in lines:
                if ptr < setor:
                    fw.write(line)
                if ptr > setor:
                    corrigido = int(line.split(';')[0]) - 1
                    partes = line.split(';')
                    fw.write(f"{corrigido};{partes[1]};{partes[2]};{partes[3]};{partes[4]}")
                ptr += 1
            print("Deletado")