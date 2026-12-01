import streamlit as st
import pandas as pd
import requests
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Dashboard GECIP", layout="wide")

st.title("📊 Dashboard de Projetos - GECIP / BHTrans")

# ATENÇÃO: COLE AQUI O SEU NOVO LINK DO APPS SCRIPT!
API_URL = "https://script.google.com/macros/s/AKfycbzkS3w-VWJqI3Jry72W08jNthhNQ5hxd4Un_njsL2466oxIdVf_YHigP7n5kqyil8L9Ng/exec"

@st.cache_data(ttl=60)
def carregar_dados():
    try:
        response = requests.get(API_URL)
        if response.status_code == 200:
            dados_json = response.json()

            # 1. PROCESSA A ABA PRINCIPAL
            base_raw = dados_json.get("principal", [])
            if not base_raw:
                return None, None
            colunas_base = [str(col).strip() for col in base_raw[0]]
            df = pd.DataFrame(base_raw[1:], columns=colunas_base)

            col_gecip = df.columns[0]
            df = df[df[col_gecip].astype(str).str.strip() != ""]

            colunas_data = ["Data Entrada", "Data Início", "Data Prevista Conclusão"]
            for col in colunas_data:
                if col in df.columns:
                    df[col] = df[col].astype(str).str.strip()
                    df[col] = df[col].replace(["", "None", "nan", "NaT", "NaN"], pd.NA)
                    df[col] = pd.to_datetime(df[col], errors='coerce', dayfirst=True)
                    df[col] = df[col].dt.tz_localize(None)

            if "Status" in df.columns:
                df["Status"] = df["Status"].astype(str).str.strip()

            # 2. PROCESSA A ABA DE HISTÓRICO (LOG)
            hist_raw = dados_json.get("historico", [])
            df_hist = pd.DataFrame()
            if hist_raw and len(hist_raw) > 1:
                colunas_hist = [str(col).strip() for col in hist_raw[0]]
                df_hist = pd.DataFrame(hist_raw[1:], columns=colunas_hist)
                for col in df_hist.columns:
                    if "data" in col.lower() or "início" in col.lower() or "fim" in col.lower():
                        df_hist[col] = pd.to_datetime(df_hist[col], errors='coerce', dayfirst=True)

            return df, df_hist
        else:
            return None, None
    except Exception as e:
        st.error(f"Erro ao conectar: {e}")
        return None, None

df_bruto, df_historico = carregar_dados()

if df_bruto is not None:
    st.markdown("---")
    df = df_bruto.copy()

    # === CRIAÇÃO DA BASE FILTRADA PARA GRÁFICOS ===
    if "Status" in df.columns:
        status_validos = ["Em desenvolvimento", "Em Análise", "Paralisado", "Concluído"]
        df_graficos = df[df["Status"].isin(status_validos)].copy()
    else:
        df_graficos = df.copy()

    # === FUNÇÃO PARA GRÁFICOS ===
    def plotar_barras(df_plot, coluna, titulo):
        col_real = next((c for c in df_plot.columns if coluna.lower() in c.lower()), None)
        if col_real:
            contagem = df_plot[col_real].value_counts().reset_index()
            contagem.columns = [col_real, "Quantidade"]
            fig = px.bar(contagem, x=col_real, y="Quantidade", text_auto=True)
            fig.update_layout(title=titulo, xaxis_title="", yaxis_title="", margin=dict(t=40, l=0, r=0, b=0))
            fig.update_yaxes(rangemode="nonnegative")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info(f"Coluna de '{titulo}' não encontrada.")

    # === ABAS DO SISTEMA ===
    aba_geral, aba_gantt, aba_sankey, aba_mapa, aba_relatorio, aba_dados = st.tabs([
        "📈 Visão Geral", "📅 Gantt", "🌊 Fluxo", "🗺️ Mapa", "🖨️ Relatório", "🗄️ Dados"
    ])

    # --- ABA 1: VISÃO GERAL ---
    with aba_geral:
        st.subheader("Resumo Executivo")

        status_counts = df["Status"].value_counts() if "Status" in df.columns else pd.Series()
        em_desenvolvimento = status_counts.get("Em desenvolvimento", 0)
        em_analise = status_counts.get("Em Análise", 0)
        paralisados = status_counts.get("Paralisado", 0)
        concluidos = status_counts.get("Concluído", 0)
        arquivados = status_counts.get("Arquivado", 0)
        projetos_ativos = em_desenvolvimento + em_analise + paralisados

        extensao_projetada = 0.0
        extensao_concluida = 0.0
        col_extensao = next((c for c in df.columns if "extens" in c.lower()), None)
        if col_extensao and "Status" in df.columns:
            df_ext = df.copy()
            df_ext[col_extensao] = pd.to_numeric(
                df_ext[col_extensao].astype(str).str.replace(',', '.').str.extract(r'(\d+\.?\d*)')[0],
                errors='coerce'
            ).fillna(0)
            ativos_mask = df_ext["Status"].isin(["Em desenvolvimento", "Em Análise", "Paralisado"])
            extensao_projetada = df_ext.loc[ativos_mask, col_extensao].sum()
            extensao_concluida = df_ext.loc[df_ext["Status"] == "Concluído", col_extensao].sum()

        col_m1, col_m2, col_m3, col_m4 = st.columns(4)
        col_m1.metric("Projetos Ativos", projetos_ativos)
        col_m2.metric("Em Desenv.", em_desenvolvimento)
        col_m3.metric("Em Análise", em_analise)
        col_m4.metric("Paralisados", paralisados)

        col_m5, col_m6, col_m7, col_m8 = st.columns(4)
        col_m5.metric("Concluídos", concluidos)
        col_m6.metric("Arquivados", arquivados)
        col_m7.metric("Extensão Projetada (km)", f"{extensao_projetada:.2f}".replace('.', ','))
        col_m8.metric("Extensão Concluída (km)", f"{extensao_concluida:.2f}".replace('.', ','))

        st.markdown("---")

        if "Status" in df.columns:
            df_ativos = df[df["Status"].isin(["Em desenvolvimento", "Em Análise", "Paralisado"])].copy()
        else:
            df_ativos = df.copy()

        st.markdown("**Análise de Projetos Ativos**")

        if "Letras" in df_ativos.columns:
            df_letras = df_ativos.copy()
            mapa_letras = {"H": "Horizontal (H)", "V": "Vertical (V)", "F": "Físico (F)", "S": "Semafórico (S)", "I": "Indicativa (I)"}
            df_letras["Letras"] = df_letras["Letras"].astype(str).str.strip().str.upper().replace(mapa_letras)
        else:
            df_letras = df_ativos.copy()

        col_grafico1, col_grafico2 = st.columns(2)
        with col_grafico1: plotar_barras(df_ativos, "Fase", "Projetos por Fase")
        with col_grafico2: plotar_barras(df_letras, "Letras", "Tipo de Projeto")

        st.write("")

        col_grafico3, col_grafico4 = st.columns(2)
        with col_grafico3: plotar_barras(df_ativos, "Analista", "Projetos por Analista")
        with col_grafico4: plotar_barras(df_ativos, "Técnico", "Projetos por Técnico/Estagiário")

        st.write("")

        col_grafico5, col_grafico6 = st.columns(2)
        with col_grafico5: plotar_barras(df_ativos, "Planejamento", "Planejamento")
        with col_grafico6: plotar_barras(df_ativos, "Demanda", "Origem da Demanda")

        st.markdown("---")
        st.subheader("Status Detalhado dos Projetos")
        if "Status" in df.columns and "Identificação" in df.columns:
            col_list1, col_list2, col_list3, col_list4 = st.columns(4)
            def listar_projetos(status_alvo):
                df_status = df[df["Status"] == status_alvo]
                if not df_status.empty:
                    for _, row in df_status.iterrows():
                        ident = row.get("Identificação", "Sem ID")
                        bairro = row.get("Bairro", "")
                        if pd.notna(bairro) and str(bairro).strip() != "":
                            st.markdown(f"🔸 **{ident}** - {bairro}")
                        else:
                            st.markdown(f"🔸 **{ident}**")
                else:
                    st.caption("Nenhum projeto nesta etapa.")

            with col_list1:
                st.markdown("⚙️ **Em Desenv.**")
                listar_projetos("Em desenvolvimento")
            with col_list2:
                st.markdown("🔍 **Em Análise**")
                listar_projetos("Em Análise")
            with col_list3:
                st.markdown("⏸️ **Paralisado**")
                listar_projetos("Paralisado")
            with col_list4:
                st.markdown("✅ **Concluído**")
                listar_projetos("Concluído")

    # --- ABA 2: GANTT (CRONOGRAMA DETALHADO - CORREÇÃO FINAL DEFINITIVA) ---
    with aba_gantt:
        st.subheader("📊 Passo 2: Cronograma Detalhado")

        col_gecip_g = "Nº GECIP"
        col_ini_g = "Data Início"
        col_fim_g = "Data Prevista Conclusão"
        col_status_g = "Status"
        col_gecip_h = "Nº GECIP"
        col_campo = "Campo Modificado"
        col_antigo_h = "Antigo"
        col_novo = "Novo"
        col_data_h = "Data"

        def parse_data_br(valor):
            """Converte string de data brasileira para datetime sem timezone"""
            if pd.isna(valor):
                return pd.NaT
            
            valor_str = str(valor).strip()
            
            if valor_str.lower() in ["", "nan", "none", "nat", "null"]:
                return pd.NaT
            
            # Se já for datetime, apenas remove timezone
            if isinstance(valor, pd.Timestamp):
                return valor.tz_localize(None) if valor.tz is not None else valor
            
            try:
                # Tenta parsing explícito com formato brasileiro
                # Suporta: "DD/MM/YYYY HH:MM:SS", "DD/MM/YYYY", etc.
                return pd.to_datetime(valor_str, dayfirst=True).tz_localize(None)
            except:
                try:
                    # Segunda tentativa com inferência automática
                    return pd.to_datetime(valor_str, infer_datetime_format=True).tz_localize(None)
                except:
                    return pd.NaT

        # Seleção de Projeto
        df_graficos[col_gecip_g] = df_graficos[col_gecip_g].astype(str).str.strip()
        lista_projetos = sorted(df_graficos[col_gecip_g].unique().tolist())
        projeto_selecionado = st.selectbox("Selecione o projeto para visualizar o gráfico:", lista_projetos)

        dados_gantt = []
        agora = pd.Timestamp.now().tz_localize(None)

        # A. Captura Prazo Planejado
        row_proj = df_graficos[df_graficos[col_gecip_g] == projeto_selecionado].iloc[0]
        dt_ini = parse_data_br(row_proj[col_ini_g])
        dt_fim = parse_data_br(row_proj[col_fim_g])

        if pd.notna(dt_ini) and pd.notna(dt_fim):
            dados_gantt.append({
                "Atividade": "1. Prazo Planejado",
                "Fase": "Planejado", "Início": dt_ini, "Fim": dt_fim, "Cor": "Planejado"
            })

        # --- B. CAPTURA HISTÓRICO DE FASES (LÓGICA 100% CORRIGIDA) ---
        if not df_historico.empty:
            # Filtra apenas alterações de fase do projeto selecionado
            df_hist_projeto = df_historico[
                (df_historico[col_gecip_h].astype(str).str.strip() == projeto_selecionado) &
                (df_historico[col_campo].astype(str).str.strip().str.lower() == "fase")
            ].copy()

            # Captura o status para a regra 2.1 (padronizado para minúsculo)
            status_atual = str(row_proj[col_status_g]).strip().lower()

            if not df_hist_projeto.empty:
                # 1. Tratamento CORRETO das datas
                # Aplica parse_data_br em cada valor individualmente
                df_hist_projeto[col_data_h] = df_hist_projeto[col_data_h].apply(parse_data_br)
                
                # Separa registros com data (já aconteceram) e sem data (fase atual)
                df_hist_com_data = df_hist_projeto.dropna(subset=[col_data_h]).sort_values(by=col_data_h).copy()
                df_hist_sem_data = df_hist_projeto[df_hist_projeto[col_data_h].isna()].copy()
                
                # DEBUG: Mostra o que foi capturado
                with st.expander("🔍 Debug - Dados do Histórico"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write("Registros com data (ordenados):")
                        st.dataframe(df_hist_com_data[[col_antigo_h, col_novo, col_data_h]])
                    with col2:
                        st.write("Registros sem data:")
                        st.dataframe(df_hist_sem_data[[col_antigo_h, col_novo, col_data_h]] if not df_hist_sem_data.empty else pd.DataFrame())
                    st.write(f"Status atual: {status_atual}")
                    st.write(f"Data início projeto: {dt_ini}")
                
                # Lista para montar a sequência de fases
                sequencia_fases = []
                
                # 2. FASE ZERO: Primeiro valor "Antigo" do primeiro registro com data
                if not df_hist_com_data.empty:
                    primeiro_registro = df_hist_com_data.iloc[0]
                    fase_zero = str(primeiro_registro[col_antigo_h]).strip()
                    data_primeira_mudanca = primeiro_registro[col_data_h]
                    
                    if fase_zero.lower() not in ['nan', 'vazio', ''] and pd.notna(dt_ini):
                        if dt_ini < data_primeira_mudanca:
                            sequencia_fases.append({
                                "fase": fase_zero,
                                "inicio": dt_ini,
                                "fim": data_primeira_mudanca
                            })
                    
                    # 3. FASES INTERMEDIÁRIAS (encadeamento linha a linha do histórico)
                    for i in range(len(df_hist_com_data)):
                        linha = df_hist_com_data.iloc[i]
                        nome_fase = str(linha[col_novo]).strip()
                        data_inicio = linha[col_data_h]
                        
                        # Determina o fim da fase
                        if i < len(df_hist_com_data) - 1:
                            # Tem próxima mudança registrada: termina quando a próxima começa
                            data_fim = df_hist_com_data.iloc[i+1][col_data_h]
                        else:
                            # ÚLTIMA LINHA COM DATA
                            if not df_hist_sem_data.empty:
                                # Existe um registro sem data = fase atual ainda não concluída
                                # Esta fase intermediária já terminou (quando começou a próxima)
                                # Mas não sabemos a data exata, então pulamos ela
                                continue
                            else:
                                # É realmente a última fase registrada
                                # APLICA REGRA 2.1
                                if status_atual in ["em desenvolvimento", "em análise", "em andamento"]:
                                    data_fim = agora
                                else:
                                    # Projeto finalizado: termina na data da última alteração
                                    data_fim = data_inicio
                        
                        if nome_fase.lower() not in ['nan', 'vazio', '']:
                            sequencia_fases.append({
                                "fase": nome_fase,
                                "inicio": data_inicio,
                                "fim": data_fim
                            })
                
                # 4. FASE ATUAL (registro sem data = fase em andamento)
                if not df_hist_sem_data.empty:
                    # Pega o último registro sem data (fase mais recente)
                    ultimo_sem_data = df_hist_sem_data.iloc[-1]
                    fase_atual = str(ultimo_sem_data[col_novo]).strip()
                    
                    # O início é a data da última mudança registrada (com data)
                    if not df_hist_com_data.empty:
                        data_inicio = df_hist_com_data.iloc[-1][col_data_h]
                    else:
                        data_inicio = dt_ini if pd.notna(dt_ini) else agora
                    
                    # APLICA REGRA 2.1
                    if status_atual in ["em desenvolvimento", "em análise", "em andamento"]:
                        data_fim = agora
                    else:
                        data_fim = data_inicio
                    
                    if fase_atual.lower() not in ['nan', 'vazio', '']:
                        sequencia_fases.append({
                            "fase": fase_atual,
                            "inicio": data_inicio,
                            "fim": data_fim
                        })
                
                # 5. Se não tem NENHUM registro com data (caso extremo)
                elif not df_hist_sem_data.empty:
                    fase_atual = str(df_hist_sem_data.iloc[-1][col_novo]).strip()
                    data_inicio = dt_ini if pd.notna(dt_ini) else agora
                    
                    if status_atual in ["em desenvolvimento", "em análise", "em andamento"]:
                        data_fim = agora
                    else:
                        data_fim = data_inicio
                    
                    if fase_atual.lower() not in ['nan', 'vazio', '']:
                        sequencia_fases.append({
                            "fase": fase_atual,
                            "inicio": data_inicio,
                            "fim": data_fim
                        })
                
                # 6. CONSTRÓI AS BARRAS DO GANTT
                for seq in sequencia_fases:
                    if pd.notna(seq["inicio"]) and pd.notna(seq["fim"]) and seq["fim"] >= seq["inicio"]:
                        dados_gantt.append({
                            "Atividade": "2. Execução Real",
                            "Fase": seq["fase"],
                            "Início": seq["inicio"],
                            "Fim": seq["fim"],
                            "Cor": "Real"
                        })
                
                # Debug da sequência final
                with st.expander("🛠️ Debug - Sequência Final"):
                    if sequencia_fases:
                        df_seq = pd.DataFrame(sequencia_fases)
                        st.dataframe(df_seq)
                    else:
                        st.write("Nenhuma fase na sequência")
            else:
                st.info("Este projeto não possui registro de alteração de fase no histórico.")
        else:
            st.warning("Dados de histórico não disponíveis para análise cronológica.")

        # C. Renderização do Gráfico
        if dados_gantt:
            df_plot = pd.DataFrame(dados_gantt)

            # Criamos o gráfico de Timeline
            fig = px.timeline(
                df_plot,
                x_start="Início",
                x_end="Fim",
                y="Atividade",
                color="Fase",
                text="Fase",
                hover_data=["Início", "Fim"]
            )

            # Customização Visual
            fig.update_yaxes(autorange="reversed")
            fig.update_layout(
                showlegend=True,
                height=400,
                margin=dict(l=10, r=10, t=50, b=10),
                xaxis_title="Linha do Tempo",
                yaxis_title=""
            )
            fig.update_traces(textposition='inside', insidetextanchor='middle')

            # Forçar a barra de Planejamento a ser cinza clara e ficar no fundo
            fig.for_each_trace(lambda t: t.update(marker_color='#E5E7E9') if t.name == "Planejado" else ())

            st.plotly_chart(fig, use_container_width=True)

            # Tabela final para conferência
            with st.expander("📊 Tabela Final (Dados do Gráfico)"):
                st.dataframe(df_plot)
        else:
            st.warning("Sem dados suficientes para gerar o gráfico.")
                        
    # --- ABA 3: SANKEY ---
    with aba_sankey:
        st.subheader("Fluxo de Projetos")
        col_antigo = next((c for c in df_historico.columns if "antigo" in str(c).lower()), None)
        if not df_historico.empty and all([col_campo, col_antigo, col_novo]):
            df_fl = df_historico[df_historico[col_campo].astype(str).str.strip().str.lower() == "fase"].copy()
            if not df_fl.empty:
                df_fl[col_antigo] = df_fl[col_antigo].replace("Vazio", "Início")
                agr = df_fl.groupby([col_antigo, col_novo]).size().reset_index(name='v')
                labs = list(set(agr[col_antigo].tolist() + agr[col_novo].tolist()))
                d_l = {l: i for i, l in enumerate(labs)}
                fig_s = go.Figure(go.Sankey(node=dict(label=labs), link=dict(source=[d_l[o] for o in agr[col_antigo]], target=[d_l[d] for d in agr[col_novo]], value=agr['v'])))
                st.plotly_chart(fig_s, use_container_width=True)

# --- ABA 4: MAPA ---
    with aba_mapa:
        st.subheader("Distribuição Geográfica")
        coords = {
            "Centro-Sul": [-19.9360, -43.9352],
            "Hipercentro": [-19.9190, -43.9386],
            "Pampulha": [-19.8587, -43.9723],
            "Venda Nova": [-19.8055, -43.9774],
            "Barreiro": [-19.9776, -44.0232],
            "Nordeste": [-19.8703, -43.9238],
            "Noroeste": [-19.9149, -43.9880],
            "Leste": [-19.9174, -43.9056],
            "Oeste": [-19.9463, -43.9806],
            "Norte": [-19.8242, -43.9360],
        }
        if "Regional" in df.columns:
            df_m = df["Regional"].value_counts().reset_index()
            df_m.columns = ["Reg", "Qtd"]
            df_m["Lat"] = df_m["Reg"].map(lambda x: coords.get(str(x).strip(), [None, None])[0])
            df_m["Lon"] = df_m["Reg"].map(lambda x: coords.get(str(x).strip(), [None, None])[1])
            df_m = df_m.dropna(subset=["Lat", "Lon"])
            if not df_m.empty:
                fig_mapa = px.scatter_map(
                    df_m,
                    lat="Lat",
                    lon="Lon",
                    size="Qtd",
                    color="Qtd",
                    hover_name="Reg",
                    center={"lat": -19.9167, "lon": -43.9345},
                    zoom=10.5,
                    map_style="carto-positron",
                )
                fig_mapa.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0})
                st.plotly_chart(fig_mapa, use_container_width=True)
    # --- ABA 5: RELATÓRIO ---
    with aba_relatorio:
        st.subheader("Gerador de Relatórios")
        f1, f2 = st.columns(2)
        df_f = df.copy()
        with f1:
            if "Status" in df.columns:
                s_sel = st.multiselect("Status", df["Status"].unique())
                if s_sel: df_f = df_f[df_f["Status"].isin(s_sel)]
        with f2:
            if "Analista" in df.columns:
                a_sel = st.multiselect("Analista", df["Analista"].unique())
                if a_sel: df_f = df_f[df_f["Analista"].isin(a_sel)]
        st.write(f"Resultados: {len(df_f)}")
        st.dataframe(df_f, use_container_width=True)

    # --- ABA 6: DADOS ---
    with aba_dados:
        st.subheader("Base Bruta")
        st.dataframe(df)
        if not df_historico.empty:
            st.write("Histórico")
            st.dataframe(df_historico)

else:
    st.error("Não foi possível carregar os dados. Verifique a API_URL.")
