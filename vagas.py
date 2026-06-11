# USAGE
# python vagas.py -v [video path] -l -s [sector name]

import argparse
import numpy as np  # type: ignore
import funcoesComuns as func
import cadastro as cad
import monitorar as monitor

nulo = "sem_nome"
ap = argparse.ArgumentParser()
ap.add_argument("-v", "--video", help="path to input video")
ap.add_argument("-s", "--setor", default=nulo, help="informa o nome do setor")
ap.add_argument("-a", "--add", action="store_true", help="cadastrar novo setor")
ap.add_argument("-d", "--delete", action="store_true", help="Deletar setor cadastrado")
ap.add_argument("-l", "--log", action="store_true", help="gerar log")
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
