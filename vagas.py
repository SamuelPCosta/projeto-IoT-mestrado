# USAGE
# python vagas.py -v video [-s nome_do_setor] [-c 0 ou 1]

import argparse
import numpy as np  # type: ignore
import funcoesComuns as func
import cadastro as cad
import monitorar as monitor

nulo = "sem_nome"
ap = argparse.ArgumentParser()
ap.add_argument("-v", "--video", help="path to input video")
ap.add_argument("-s", "--setor", default=nulo, help="informa o nome do setor")
ap.add_argument("-a", "--add", type=int, default=0,
                help="[0] - monitoramento das vagas | [1] - cadastra novo setor")
ap.add_argument("-d", "--delete", type=int, default=0,
                help="[0] - nenhuma alteracao | [1] - exlcuir um setor")
ap.add_argument("-l", "--log", type=int, default=0,
                help="[0] - não gera log | [1] - gera log")
args = vars(ap.parse_args())


def main():
    func.header()
    if (args["add"] == 1):
        cad.addSector(args)
    elif (args["delete"] == 1):
        cad.delete()
    else:
        monitor.monitor(args)


if __name__ == '__main__':
    main()
