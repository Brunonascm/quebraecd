import streamlit as st
import io
import zipfile
import math

st.set_page_config(page_title="Divisor de SPED ECD", page_icon="✂️", layout="centered")

st.title("✂️ Divisor de SPED ECD")
st.write("Faça o upload do seu arquivo SPED e escolha a melhor estratégia de divisão para a importação na Domínio.")

uploaded_file = st.file_uploader("Selecione o arquivo SPED (.txt)", type=['txt'])

if uploaded_file is not None:
    tamanho_mb = uploaded_file.size / (1024 * 1024)
    st.info(f"Tamanho do arquivo: {tamanho_mb:.2f} MB")

    # Opções de Divisão
    st.divider()
    st.subheader("Como deseja dividir o arquivo?")
    modo = st.radio(
        "Selecione o método:",
        ["Por quantidade de linhas", "Por quantidade de arquivos", "Por meses (Competência)"],
        label_visibility="collapsed"
    )

    # Variáveis de configuração baseadas na escolha
    linhas_por_arquivo = 500000
    total_partes = 2
    
    if modo == "Por quantidade de linhas":
        linhas_por_arquivo = st.number_input("Limite de linhas por arquivo:", min_value=50000, value=500000, step=50000)
        st.caption("Recomendado: 500.000 linhas para garantir estabilidade na Domínio.")
        
    elif modo == "Por quantidade de partes":
        total_partes = st.number_input("Em quantas partes deseja dividir?", min_value=2, value=4, step=1)
        
    elif modo == "Por meses (Competência)":
        st.warning("⚠️ Atenção: Se um único mês tiver milhões de linhas, o arquivo daquele mês ficará grande e pode deixar a importação lenta.")

    st.divider()

    if st.button("Iniciar Divisão do Arquivo", type="primary"):
        with st.spinner("Processando o arquivo... Isso pode levar alguns minutos."):
            try:
                zip_buffer = io.BytesIO()
                
                with zipfile.ZipFile(zip_buffer, "a", zipfile.ZIP_DEFLATED, True) as zip_file:
                    cabecalho = []
                    lendo_cabecalho = True
                    contador_arquivos = 1
                    linhas_atuais = 0
                    current_file_buffer = io.StringIO()
                    
                    # Se for "Por partes", precisamos contar os I200 primeiro
                    alvo_i200_por_parte = 0
                    if modo == "Por quantidade de partes":
                        st.toast("Contando lançamentos para calcular o tamanho das partes...")
                        total_i200 = sum(1 for line in uploaded_file if line.decode('latin-1').startswith('|I200|'))
                        alvo_i200_por_parte = math.ceil(total_i200 / total_partes)
                        uploaded_file.seek(0) # Volta o arquivo para o início para a leitura real
                        contador_i200_atual = 0

                    mes_vigente = None # Usado para o modo "Por meses"

                    for raw_line in uploaded_file:
                        linha = raw_line.decode('latin-1') 
                        
                        # 1. Capturar o cabeçalho (Bloco 0)
                        if lendo_cabecalho:
                            if linha.startswith('|I200|'):
                                lendo_cabecalho = False
                                current_file_buffer.writelines(cabecalho)
                                linhas_atuais = len(cabecalho)
                                
                                # Se for por mês, já define qual é o primeiro mês
                                if modo == "Por meses (Competência)":
                                    campos = linha.split('|')
                                    if len(campos) >= 3:
                                        data_str = campos[2] # Pega o DDMMAAAA
                                        mes_vigente = data_str[2:6] # Pega MMAAAA
                            else:
                                cabecalho.append(linha)
                                continue

                        # 2. Lógicas de Quebra (Sempre no I200)
                        deve_quebrar = False
                        
                        if linha.startswith('|I200|'):
                            if modo == "Por quantidade de linhas":
                                if linhas_atuais >= linhas_por_arquivo:
                                    deve_quebrar = True
                                    
                            elif modo == "Por quantidade de partes":
                                contador_i200_atual += 1
                                if contador_i200_atual > alvo_i200_por_parte:
                                    deve_quebrar = True
                                    contador_i200_atual = 1 # Reseta a contagem para o próximo arquivo
                                    
                            elif modo == "Por meses (Competência)":
                                campos = linha.split('|')
                                if len(campos) >= 3:
                                    data_str = campos[2]
                                    mes_linha = data_str[2:6] # MMAAAA
                                    if mes_linha != mes_vigente:
                                        deve_quebrar = True
                                        mes_vigente = mes_linha

                        # 3. Executa a quebra se a condição foi atingida
                        if deve_quebrar:
                            nome_arquivo = f"sped_parte_{contador_arquivos}.txt"
                            if modo == "Por meses (Competência)" and mes_vigente:
                                # Nomeia o arquivo com o mês/ano se estiver no modo mensal (Ex: sped_052023.txt)
                                nome_arquivo = f"sped_mes_{mes_vigente}.txt"
                                
                            zip_file.writestr(nome_arquivo, current_file_buffer.getvalue().encode('latin-1'))
                            contador_arquivos += 1
                            
                            current_file_buffer = io.StringIO()
                            current_file_buffer.writelines(cabecalho)
                            linhas_atuais = len(cabecalho)

                        # 4. Escreve a linha no buffer
                        current_file_buffer.write(linha)
                        linhas_atuais += 1
                    
                    # Salva o último pedaço que sobrou na memória
                    if current_file_buffer.tell() > 0:
                        nome_arquivo = f"sped_parte_{contador_arquivos}.txt"
                        if modo == "Por meses (Competência)" and mes_vigente:
                            nome_arquivo = f"sped_mes_{mes_vigente}.txt"
                        zip_file.writestr(nome_arquivo, current_file_buffer.getvalue().encode('latin-1'))
                
                st.success("🎉 Divisão concluída com sucesso! Os arquivos estão prontos para download.")
                
                st.download_button(
                    label="⬇️ Baixar Arquivos Divididos (ZIP)",
                    data=zip_buffer.getvalue(),
                    file_name="sped_dividido.zip",
                    mime="application/zip",
                    use_container_width=True
                )

            except Exception as e:
                st.error(f"Ocorreu um erro ao processar o arquivo: {e}")
