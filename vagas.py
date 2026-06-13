# USAGE
# python vagas.py

import cv2  # type: ignore
import numpy as np  # type: ignore
import json
import os
import funcoesComuns as func
import cadastro as cad
import monitorar as monitor

def main():
    func.header()
    tela_menu = np.zeros((720, 1280, 3), dtype="uint8")
    tela_menu[:] = (240, 240, 240)
    
    cv2.rectangle(tela_menu, (0, 0), (1280, 250), (200, 200, 200), -1)
    cad.putTextOpenCV(tela_menu, "SELECIONE UMA OPCAO:", (30, 45), tamanho_fonte=1.1, cor=(0, 0, 0), espessura=3)
    cad.putTextOpenCV(tela_menu, "[1] Monitorar Setor", (50, 100), tamanho_fonte=0.9, espessura=2)
    cad.putTextOpenCV(tela_menu, "[2] Cadastrar Novo Setor", (50, 150), tamanho_fonte=0.9, espessura=2)
    cad.putTextOpenCV(tela_menu, "[3] Deletar Setor", (50, 200), tamanho_fonte=0.9, espessura=2)
    cad.putTextOpenCV(tela_menu, "[ESC] Sair", (50, 240), tamanho_fonte=0.9, cor=(0, 0, 180), espessura=2)
    
    nome_janela = "Cadastro/Exclusao via Interface"
    cv2.namedWindow(nome_janela, cv2.WINDOW_NORMAL)
    cv2.setWindowProperty(nome_janela, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    
    cv2.imshow(nome_janela, tela_menu)
    
    while True:
        key = cv2.waitKey(0) & 0xFF
        if key == ord('1'):
            banco_vazio = True
            
            # Verifica se o arquivo existe e se tem algum setor cadastrado
            if os.path.exists('setores.json'):
                try:
                    with open('setores.json', 'r') as f:
                        banco_dados = json.load(f)
                        if len(banco_dados) > 0:
                            banco_vazio = False
                except:
                    pass
            
            cv2.destroyAllWindows()
            
            if banco_vazio:
                print("Nenhum setor cadastrado encontrado! Redirecionando para o cadastro...")
                args_simulados = {"add": True, "delete": False, "setor": "sem_nome", "video": None}
                cad.addSector(args_simulados)
            else:
                args_simulados = {"add": False, "delete": False, "setor": "sem_nome", "video": None}
                monitor.monitor(args_simulados)
            break
            
        elif key == ord('2'):
            args_simulados = {"add": True, "delete": False, "setor": "sem_nome", "video": None}
            cv2.destroyAllWindows()
            cad.addSector(args_simulados)
            break
        elif key == ord('3'):
            cv2.destroyAllWindows()
            cad.delete()
            break
        elif key == 27: # ESC
            cv2.destroyAllWindows()
            break

if __name__ == '__main__':
    main()