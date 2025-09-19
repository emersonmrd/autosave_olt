import time
import os
import paramiko
import pandas as pd
from dotenv import load_dotenv
import re

load_dotenv()

# =========================
# CONFIGURAÇÕES
# =========================
PORT = 22
LOGIN = os.getenv("LOGIN")
PASSWORD = os.getenv("PASSWORD")

# =========================
# CONFIGURAÇÃO DE TESTE
# =========================
MODO_TESTE = False  # True = testa só um host, False = lê do CSV
HOST_TESTE = "10.147.112.2"
VENDOR_TESTE = "zte"  # Coloque em minúsculo
# =========================


# Função para carregar comandos de acordo com o vendor
def carregar_comandos(vendor):
    caminho = f"script_{vendor}.txt"
    try:
        with open(caminho, 'r') as arquivo:
            comandos = [linha.strip() for linha in arquivo if linha.strip()]
        return comandos
    except Exception as e:
        print(f"[ERRO] Ao ler o arquivo '{caminho}': {e}")
        return []


# Função para conectar e executar comandos
def configure_and_run_command(host, port, username, password, commands, vendor):
    try:
        ssh_client = paramiko.SSHClient()
        ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        print(f"[INFO] Conectando ao host {host}:{port}...")
        ssh_client.connect(
            hostname=host,
            port=port,
            username=username,
            password=password,
            timeout=10
        )
        print(f"[SUCESSO] Conexão estabelecida com {host}")

        channel = ssh_client.invoke_shell()
        time.sleep(1)

        for command in commands:
            channel.send(command + "\n")
            time.sleep(1)
            if vendor.lower() == "huawei":
                channel.send("\n")
                time.sleep(1)

        time.sleep(5)
        output = channel.recv(65535).decode('utf-8')

        ssh_client.close()
        if MODO_TESTE == "True":
            print(output)
        return output

    except Exception as e:
        print(f"[ERRO] Falha ao conectar/executar em {host}: {e}")
        return None


# Função para verificar se o autosave está habilitado
def verificar_autosave(vendor, output):
    if not output:
        return False

    if vendor.lower() == "fiberhome":
        return "Auto Save  :  enable" in output

    elif vendor.lower() == "huawei":
        return "System autosave interval switch: on" in output

    elif vendor.lower() == "zte":
        return bool(re.search(r"everyday", output, re.IGNORECASE))

    return False


# Função principal
def main():
    if MODO_TESTE:
        print("[INFO] Modo de teste ativado")
        comandos = carregar_comandos(VENDOR_TESTE)
        if not comandos:
            print(f"[AVISO] Nenhum comando encontrado para {VENDOR_TESTE} ({HOST_TESTE})")
            return

        output = configure_and_run_command(HOST_TESTE, PORT, LOGIN, PASSWORD, comandos, VENDOR_TESTE)
        
        if output is None:
            status = "FALHA DE CONEXÃO"
        else:
            habilitado = verificar_autosave(VENDOR_TESTE, output)
            status = "HABILITADO" if habilitado else "NÃO HABILITADO"
            
        print(f"[RESULTADO TESTE] {VENDOR_TESTE} - {HOST_TESTE}: {status}")
        return  # <-- Aqui sim está dentro do IF e só executa se for MODO_TESTE

    # =========================
    # MODO NORMAL (lendo CSV)
    # =========================
    try:
        df_hosts = pd.read_csv("olts.csv")
    except Exception as e:
        print(f"[ERRO] Falha ao ler olts.csv: {e}")
        return

    if not {"host", "vendor"}.issubset(df_hosts.columns):
        print("[ERRO] CSV deve conter colunas 'host' e 'vendor'")
        return

    resultados = []
    for _, row in df_hosts.iterrows():
        host = row["host"]
        vendor = str(row["vendor"]).lower()  # Garantir minúsculas

        comandos = carregar_comandos(vendor)
        if not comandos:
            print(f"[AVISO] Nenhum comando encontrado para {vendor} ({host})")
            continue

        output = configure_and_run_command(host, PORT, LOGIN, PASSWORD, comandos, vendor)
        if output is None:
            status = "FALHA DE CONEXÃO"
        else:
            habilitado = verificar_autosave(vendor, output)
            status = "HABILITADO" if habilitado else "NÃO HABILITADO"

        resultados.append({
            "host": host,
            "vendor": vendor,
            "autosave_habilitado": status
        })
        
        print(f"[RESULTADO] {vendor} - {host}: {status}")

    pd.DataFrame(resultados).to_csv("resultado_autosave.csv", index=False)
    print("\n[INFO] Resultado salvo em 'resultado_autosave.csv'")


if __name__ == "__main__":
    main()
