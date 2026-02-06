"""
Sistema de Feedback BazeX/QBeeX - Versão de Produção
Otimizado para deployment permanente com performance e segurança
"""

import streamlit as st
import sqlite3
import json
import os
from datetime import datetime, timedelta
from textblob import TextBlob
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from openai import OpenAI
import hashlib
import time

# =====================================================
# CONFIGURAÇÕES DE PRODUÇÃO
# =====================================================

# Configurações
APP_VERSION = "2.0.0"
APP_NAME = "BazeX/QBeeX Feedback System"
DB_PATH = os.getenv("DB_PATH", "bazex_feedback.db")
JSON_BACKUP_DIR = os.getenv("BACKUP_DIR", "feedback_backups")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MAX_FEEDBACKS_PER_USER_DAY = 5
CACHE_TTL = 3600  # 1 hora

# Criar diretórios necessários
os.makedirs(JSON_BACKUP_DIR, exist_ok=True)

# =====================================================
# CONFIGURAÇÃO DA PÁGINA
# =====================================================

st.set_page_config(
    page_title=f"{APP_NAME} - Produção",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        'Get Help': 'https://bazex.com/help',
        'Report a bug': 'https://bazex.com/bugs',
        'About': f"{APP_NAME} v{APP_VERSION} - Sistema profissional de coleta e análise de feedback"
    }
)

# =====================================================
# CSS CUSTOMIZADO PROFISSIONAL
# =====================================================

st.markdown("""
    <style>
    /* Tema escuro profissional */
    .stApp {
        background: linear-gradient(135deg, #0a0e1a 0%, #1a1f35 100%);
    }
    
    /* Header customizado */
    .main-header {
        background: linear-gradient(90deg, #00d4ff 0%, #7c3aed 100%);
        padding: 20px;
        border-radius: 10px;
        margin-bottom: 30px;
        box-shadow: 0 4px 6px rgba(0, 212, 255, 0.3);
    }
    
    .main-header h1 {
        color: white;
        margin: 0;
        font-size: 2.5rem;
        font-weight: 700;
    }
    
    .main-header p {
        color: rgba(255, 255, 255, 0.9);
        margin: 5px 0 0 0;
        font-size: 1.1rem;
    }
    
    /* Cards com glassmorphism */
    .metric-card {
        background: rgba(255, 255, 255, 0.05);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 15px;
        padding: 20px;
        margin: 10px 0;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
    }
    
    /* Botões estilizados */
    .stButton>button {
        background: linear-gradient(90deg, #00d4ff 0%, #7c3aed 100%);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 12px 24px;
        font-weight: 600;
        transition: all 0.3s ease;
        box-shadow: 0 4px 15px rgba(0, 212, 255, 0.3);
    }
    
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(0, 212, 255, 0.5);
    }
    
    /* Inputs estilizados */
    .stTextInput>div>div>input,
    .stTextArea>div>div>textarea,
    .stSelectbox>div>div>select {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(0, 212, 255, 0.3);
        border-radius: 10px;
        color: white;
        padding: 12px;
    }
    
    /* Tabs estilizadas */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: rgba(255, 255, 255, 0.05);
        padding: 10px;
        border-radius: 10px;
    }
    
    .stTabs [data-baseweb="tab"] {
        background: transparent;
        border-radius: 8px;
        color: rgba(255, 255, 255, 0.7);
        font-weight: 500;
        padding: 10px 20px;
    }
    
    .stTabs [aria-selected="true"] {
        background: linear-gradient(90deg, #00d4ff 0%, #7c3aed 100%);
        color: white;
    }
    
    /* Expanders estilizados */
    .streamlit-expanderHeader {
        background: rgba(255, 255, 255, 0.05);
        border-radius: 10px;
        border: 1px solid rgba(0, 212, 255, 0.2);
    }
    
    /* Métricas customizadas */
    [data-testid="stMetricValue"] {
        font-size: 2rem;
        font-weight: 700;
        background: linear-gradient(90deg, #00d4ff 0%, #7c3aed 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    
    /* Footer */
    .footer {
        text-align: center;
        padding: 20px;
        color: rgba(255, 255, 255, 0.5);
        font-size: 0.9rem;
        border-top: 1px solid rgba(255, 255, 255, 0.1);
        margin-top: 50px;
    }
    
    /* Scrollbar customizada */
    ::-webkit-scrollbar {
        width: 10px;
        height: 10px;
    }
    
    ::-webkit-scrollbar-track {
        background: rgba(255, 255, 255, 0.05);
    }
    
    ::-webkit-scrollbar-thumb {
        background: linear-gradient(180deg, #00d4ff 0%, #7c3aed 100%);
        border-radius: 5px;
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: linear-gradient(180deg, #00e5ff 0%, #8c4afd 100%);
    }
    
    /* Animações */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    .animated {
        animation: fadeIn 0.5s ease-out;
    }
    
    /* Responsividade */
    @media (max-width: 768px) {
        .main-header h1 {
            font-size: 1.8rem;
        }
        
        .main-header p {
            font-size: 0.9rem;
        }
    }
    </style>
""", unsafe_allow_html=True)

# =====================================================
# FUNÇÕES DE BANCO DE DADOS
# =====================================================

@st.cache_resource
def init_database():
    """Inicializa o banco de dados (cached para performance)"""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            user_id TEXT,
            username TEXT,
            rating INTEGER CHECK(rating >= 1 AND rating <= 5),
            category TEXT,
            feedback_text TEXT,
            context_page TEXT,
            context_feature TEXT,
            session_duration INTEGER,
            sentiment_score REAL,
            sentiment_label TEXT,
            processed BOOLEAN DEFAULT 0,
            included_in_summary TEXT,
            ip_hash TEXT,
            user_agent TEXT
        )
    ''')
    
    # Índices para performance
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON feedback(timestamp)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_processed ON feedback(processed)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_id ON feedback(user_id)')
    
    conn.commit()
    conn.close()
    return True

def get_db_connection():
    """Retorna conexão com o banco de dados"""
    return sqlite3.connect(DB_PATH, check_same_thread=False)

# =====================================================
# FUNÇÕES DE ANÁLISE
# =====================================================

@st.cache_data(ttl=300)  # Cache por 5 minutos
def analyze_sentiment(text):
    """Analisa sentimento do texto (cached)"""
    if not text or len(text.strip()) < 3:
        return 0.0, "Neutro"
    
    try:
        blob = TextBlob(text)
        polarity = blob.sentiment.polarity
        
        if polarity > 0.1:
            label = "Positivo"
        elif polarity < -0.1:
            label = "Negativo"
        else:
            label = "Neutro"
        
        return round(polarity, 3), label
    except:
        return 0.0, "Neutro"

# =====================================================
# FUNÇÕES DE SEGURANÇA
# =====================================================

def hash_ip(ip):
    """Hash do IP para privacidade"""
    return hashlib.sha256(ip.encode()).hexdigest()[:16]

def check_rate_limit(user_id):
    """Verifica rate limit de feedbacks"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    yesterday = (datetime.now() - timedelta(days=1)).isoformat()
    cursor.execute('''
        SELECT COUNT(*) FROM feedback 
        WHERE user_id = ? AND timestamp >= ?
    ''', (user_id, yesterday))
    
    count = cursor.fetchone()[0]
    conn.close()
    
    return count < MAX_FEEDBACKS_PER_USER_DAY

# =====================================================
# FUNÇÕES DE COLETA
# =====================================================

def save_feedback(feedback_data):
    """Salva feedback no banco de dados"""
    try:
        sentiment_score, sentiment_label = analyze_sentiment(feedback_data.get("feedback_text", ""))
        feedback_data["sentiment_score"] = sentiment_score
        feedback_data["sentiment_label"] = sentiment_label
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO feedback (
                timestamp, user_id, username, rating, category, 
                feedback_text, context_page, context_feature, 
                session_duration, sentiment_score, sentiment_label,
                ip_hash, user_agent
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            feedback_data.get("timestamp", datetime.now().isoformat()),
            feedback_data.get("user_id", "anonymous"),
            feedback_data.get("username", "Usuário"),
            feedback_data.get("rating"),
            feedback_data.get("category"),
            feedback_data.get("feedback_text"),
            feedback_data.get("context_page"),
            feedback_data.get("context_feature"),
            feedback_data.get("session_duration", 0),
            sentiment_score,
            sentiment_label,
            feedback_data.get("ip_hash", ""),
            feedback_data.get("user_agent", "")
        ))
        
        conn.commit()
        conn.close()
        
        # Backup em JSON
        today = datetime.now().strftime("%Y-%m-%d")
        json_file = os.path.join(JSON_BACKUP_DIR, f"feedback_{today}.json")
        
        with open(json_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(feedback_data, ensure_ascii=False) + '\n')
        
        # Limpar cache
        st.cache_data.clear()
        
        return True
    except Exception as e:
        st.error(f"Erro ao salvar feedback: {e}")
        return False

@st.cache_data(ttl=CACHE_TTL)
def get_feedbacks_last_24h():
    """Retorna feedbacks das últimas 24 horas (cached)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    yesterday = (datetime.now() - timedelta(days=1)).isoformat()
    
    cursor.execute('''
        SELECT * FROM feedback 
        WHERE timestamp >= ? 
        ORDER BY timestamp DESC
    ''', (yesterday,))
    
    columns = [desc[0] for desc in cursor.description]
    feedbacks = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return feedbacks

@st.cache_data(ttl=CACHE_TTL)
def get_all_feedbacks(limit=100):
    """Retorna todos os feedbacks (cached)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM feedback 
        ORDER BY timestamp DESC 
        LIMIT ?
    ''', (limit,))
    
    columns = [desc[0] for desc in cursor.description]
    feedbacks = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    conn.close()
    return feedbacks

@st.cache_data(ttl=CACHE_TTL)
def calculate_metrics(feedbacks):
    """Calcula métricas (cached)"""
    if not feedbacks:
        return {
            "total": 0,
            "avg_rating": 0,
            "sentiment_distribution": {"Positivo": 0, "Neutro": 0, "Negativo": 0},
            "category_distribution": {},
            "avg_session_duration": 0
        }
    
    total = len(feedbacks)
    ratings = [f["rating"] for f in feedbacks if f.get("rating")]
    avg_rating = sum(ratings) / len(ratings) if ratings else 0
    
    sentiments = [f["sentiment_label"] for f in feedbacks if f.get("sentiment_label")]
    sentiment_dist = {
        "Positivo": sentiments.count("Positivo"),
        "Neutro": sentiments.count("Neutro"),
        "Negativo": sentiments.count("Negativo")
    }
    
    categories = [f["category"] for f in feedbacks if f.get("category")]
    category_dist = {}
    for cat in set(categories):
        category_dist[cat] = categories.count(cat)
    
    durations = [f["session_duration"] for f in feedbacks if f.get("session_duration")]
    avg_duration = sum(durations) / len(durations) if durations else 0
    
    return {
        "total": total,
        "avg_rating": round(avg_rating, 2),
        "sentiment_distribution": sentiment_dist,
        "category_distribution": category_dist,
        "avg_session_duration": int(avg_duration)
    }

# =====================================================
# INTERFACE - HEADER
# =====================================================

def render_header():
    """Renderiza header profissional"""
    st.markdown(f"""
        <div class="main-header animated">
            <h1>📊 {APP_NAME}</h1>
            <p>Sistema Profissional de Coleta e Análise de Feedback | v{APP_VERSION}</p>
        </div>
    """, unsafe_allow_html=True)

# =====================================================
# INTERFACE - FORMULÁRIO
# =====================================================

def render_feedback_form():
    """Renderiza formulário de feedback"""
    st.markdown("### 💬 Compartilhe Seu Feedback")
    st.markdown("Sua opinião é fundamental para melhorarmos continuamente o BazeX/QBeeX.")
    
    with st.form("feedback_form_prod", clear_on_submit=True):
        col1, col2 = st.columns(2)
        
        with col1:
            rating = st.select_slider(
                "⭐ Avaliação Geral",
                options=[1, 2, 3, 4, 5],
                value=4,
                help="1 = Muito insatisfeito | 5 = Muito satisfeito"
            )
        
        with col2:
            category = st.selectbox(
                "📋 Categoria",
                options=["Sugestão", "Bug/Erro", "Elogio", "Problema de UX", "Performance", "Outro"],
                help="Selecione a categoria que melhor descreve seu feedback"
            )
        
        feedback_text = st.text_area(
            "✍️ Seu Feedback",
            placeholder="Descreva sua experiência, sugestão ou problema em detalhes...",
            height=120,
            help="Quanto mais detalhes, melhor poderemos ajudar!"
        )
        
        submitted = st.form_submit_button("📤 Enviar Feedback", use_container_width=True)
        
        if submitted:
            if not feedback_text.strip():
                st.warning("⚠️ Por favor, escreva algo antes de enviar.")
                return
            
            # Verificar rate limit
            user_id = st.session_state.get("user_id", "anonymous")
            if not check_rate_limit(user_id):
                st.error(f"❌ Você atingiu o limite de {MAX_FEEDBACKS_PER_USER_DAY} feedbacks por dia. Tente novamente amanhã.")
                return
            
            # Preparar dados
            feedback_data = {
                "timestamp": datetime.now().isoformat(),
                "user_id": user_id,
                "username": st.session_state.get("username", "Usuário"),
                "rating": rating,
                "category": category,
                "feedback_text": feedback_text,
                "context_page": st.session_state.get("current_page", "Feedback"),
                "context_feature": st.session_state.get("current_feature", "feedback_form"),
                "session_duration": st.session_state.get("session_duration", 0),
                "ip_hash": hash_ip(st.session_state.get("client_ip", "unknown")),
                "user_agent": st.session_state.get("user_agent", "unknown")
            }
            
            # Salvar
            if save_feedback(feedback_data):
                st.success("✅ Feedback enviado com sucesso! Obrigado por nos ajudar a melhorar! 🚀")
                st.balloons()
                time.sleep(2)
                st.rerun()
            else:
                st.error("❌ Erro ao enviar feedback. Por favor, tente novamente.")

# =====================================================
# INTERFACE - DASHBOARD
# =====================================================

def render_dashboard():
    """Renderiza dashboard de análise"""
    st.markdown("### 📊 Dashboard de Análise")
    
    # Filtros
    col1, col2 = st.columns([3, 1])
    with col1:
        period = st.selectbox(
            "📅 Período de Análise",
            ["Últimas 24h", "Últimos 7 dias", "Últimos 30 dias", "Todos"],
            label_visibility="collapsed"
        )
    
    with col2:
        if st.button("🔄 Atualizar", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
    
    # Coletar dados
    if period == "Últimas 24h":
        feedbacks = get_feedbacks_last_24h()
    else:
        feedbacks = get_all_feedbacks(limit=1000)
    
    metrics = calculate_metrics(feedbacks)
    
    # Métricas principais
    st.markdown("#### 📈 Métricas Principais")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total de Feedbacks", metrics['total'], help="Número total de feedbacks recebidos")
    
    with col2:
        st.metric("Rating Médio", f"{metrics['avg_rating']}/5.0", help="Média de satisfação dos usuários")
    
    with col3:
        positive_pct = round(metrics['sentiment_distribution'].get('Positivo', 0) / max(metrics['total'], 1) * 100)
        st.metric("Sentimento Positivo", f"{positive_pct}%", help="Porcentagem de feedbacks positivos")
    
    with col4:
        st.metric("Tempo Médio", f"{metrics['avg_session_duration']}s", help="Tempo médio de sessão dos usuários")
    
    st.markdown("---")
    
    # Gráficos
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### 📊 Distribuição de Sentimento")
        if metrics['sentiment_distribution']:
            fig = px.pie(
                values=list(metrics['sentiment_distribution'].values()),
                names=list(metrics['sentiment_distribution'].keys()),
                color_discrete_map={
                    'Positivo': '#00d4ff',
                    'Neutro': '#fbbf24',
                    'Negativo': '#ef4444'
                },
                hole=0.4
            )
            fig.update_layout(
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                font=dict(color='white', size=14),
                showlegend=True,
                height=350
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Nenhum dado disponível")
    
    with col2:
        st.markdown("#### 📋 Distribuição por Categoria")
        if metrics['category_distribution']:
            fig = px.bar(
                x=list(metrics['category_distribution'].keys()),
                y=list(metrics['category_distribution'].values()),
                color=list(metrics['category_distribution'].values()),
                color_continuous_scale='Blues',
                text=list(metrics['category_distribution'].values())
            )
            fig.update_layout(
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                font=dict(color='white', size=14),
                xaxis_title="Categoria",
                yaxis_title="Quantidade",
                showlegend=False,
                height=350
            )
            fig.update_traces(textposition='outside')
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Nenhum dado disponível")
    
    # Lista de feedbacks
    st.markdown("---")
    st.markdown("#### 📋 Feedbacks Recentes")
    
    if feedbacks:
        for f in feedbacks[:10]:
            with st.expander(f"⭐ {f.get('rating', 'N/A')}/5 - {f.get('category', 'N/A')} - {f.get('timestamp', 'N/A')[:16]}"):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.markdown(f"**Usuário**: {f.get('username', 'Anônimo')}")
                    st.markdown(f"**Feedback**: {f.get('feedback_text', 'Sem texto')}")
                
                with col2:
                    st.markdown(f"**Sentimento**: {f.get('sentiment_label', 'N/A')}")
                    st.markdown(f"**Score**: {f.get('sentiment_score', 0)}")
                    st.markdown(f"**Contexto**: {f.get('context_page', 'N/A')}")
    else:
        st.info("📭 Nenhum feedback ainda. Seja o primeiro a enviar!")

# =====================================================
# INTERFACE - FOOTER
# =====================================================

def render_footer():
    """Renderiza footer profissional"""
    st.markdown("---")
    st.markdown(f"""
        <div class="footer">
            <p><strong>{APP_NAME}</strong> v{APP_VERSION}</p>
            <p>Desenvolvido com ❤️ para BazeX/QBeeX | © 2026 Todos os direitos reservados</p>
            <p>
                <a href="https://bazex.com" style="color: #00d4ff; text-decoration: none;">Site</a> | 
                <a href="https://bazex.com/privacy" style="color: #00d4ff; text-decoration: none;">Privacidade</a> | 
                <a href="https://bazex.com/terms" style="color: #00d4ff; text-decoration: none;">Termos</a>
            </p>
        </div>
    """, unsafe_allow_html=True)

# =====================================================
# APLICAÇÃO PRINCIPAL
# =====================================================

def main():
    """Aplicação principal"""
    # Inicializar banco de dados
    init_database()
    
    # Inicializar session state
    if "user_id" not in st.session_state:
        st.session_state.user_id = f"user_{int(time.time())}"
    
    if "session_start_time" not in st.session_state:
        st.session_state.session_start_time = datetime.now()
    
    # Calcular duração da sessão
    st.session_state.session_duration = (datetime.now() - st.session_state.session_start_time).seconds
    
    # Header
    render_header()
    
    # Sidebar
    with st.sidebar:
        st.markdown("### 🎯 Navegação")
        mode = st.radio(
            "Selecione o modo",
            ["📝 Enviar Feedback", "📊 Dashboard de Análise"],
            label_visibility="collapsed"
        )
        
        st.markdown("---")
        st.markdown("### ℹ️ Informações")
        st.caption(f"**Sessão**: {st.session_state.session_duration}s")
        st.caption(f"**Versão**: {APP_VERSION}")
        st.caption(f"**Status**: 🟢 Online")
    
    # Conteúdo principal
    if mode == "📝 Enviar Feedback":
        st.session_state.current_page = "Feedback Form"
        render_feedback_form()
    else:
        st.session_state.current_page = "Dashboard"
        render_dashboard()
    
    # Footer
    render_footer()

if __name__ == "__main__":
    main()
