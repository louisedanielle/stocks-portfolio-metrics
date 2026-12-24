import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from utils import (
    list_tickers, load_stock, compute_metrics,
    build_metadata_map,
)

# ---------- Page config ----------
st.set_page_config(
    page_title="Equity Risk Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .main { padding-top: 0rem; }
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .metric-card {
        background: #f9fafb;
        border: 1px solid #e5e7eb;
        border-radius: 10px;
        padding: 1rem 1.2rem;
    }
    .metric-label {
        font-size: 0.8rem; color: #6b7280;
        text-transform: uppercase; letter-spacing: 0.05em;
    }
    .metric-value { font-size: 1.5rem; font-weight: 600; color: #111827; }
    .metric-delta { font-size: 0.8rem; color: #6b7280; }
</style>
""", unsafe_allow_html=True)


# ---------- Cached metadata ----------
@st.cache_data(show_spinner="Resolving company names…")
def get_metadata(market: str, interval: str) -> dict[str, dict]:
    return build_metadata_map(list_tickers(market, interval), market)


def metric_card(label: str, value: str, delta: str = ""):
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">{label}</div>
        <div class="metric-value">{value}</div>
        <div class="metric-delta">{delta}</div>
    </div>
    """, unsafe_allow_html=True)


# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("### ⚙️ Controls")
    market = st.selectbox("Market", ["HK", "US"], index=0)
    interval = st.selectbox("Interval", ["1d", "1wk", "1m", "3mo"], index=0)
    tickers = list_tickers(market, interval)
    meta = get_metadata(market, interval)

    if not tickers:
        st.error(f"No CSV files found in `{market}/{interval}/`.")
        st.stop()

    name_map = {t: meta[t]["name"] for t in tickers}
    industry_map = {t: meta[t]["industry"] for t in tickers}

    view = st.radio(
        "View",
        ["Single Ticker", "Compare Two", "Compare by Industry"],
        index=0,
    )

    window = st.slider("Rolling window (periods)", 10, 120, 30)

    st.markdown("### 📅 Date range")
    use_dates = st.checkbox("Filter by date", value=True)
    start = end = None
    if use_dates:
        start = st.date_input("Start", value=None)
        end = st.date_input("End", value=None)

    st.markdown("---")
    st.caption("Data: Kaggle Global Markets OHLCV · Metrics use Adj Close")

start_str = str(start) if use_dates and start else None
end_str = str(end) if use_dates and end else None

st.title("📈 Equity Risk Dashboard")
st.caption(f"{market} equities · {interval} interval · rolling window {window}")


# =====================================================================
# VIEW 1: SINGLE TICKER
# =====================================================================
if view == "Single Ticker":
    ticker = st.selectbox(
        "Select ticker",
        tickers,
        format_func=lambda t: f"{name_map.get(t, t)} ({t})",
    )

    try:
        df = load_stock(ticker, market, interval, start=start_str, end=end_str)
        if len(df) < window:
            st.warning(f"Only {len(df)} rows available — window of {window} is too large.")
            st.stop()

        m = compute_metrics(df, interval, window)
        company = name_map.get(ticker, ticker)

        st.markdown(f"### {company} · `{ticker}`")
        st.caption(f"{m['start_date']} → {m['end_date']} · {m['n_observations']} observations")

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            metric_card("Annualized Return", f"{m['annual_return']:.2%}")
        with c2:
            metric_card("Annualized Volatility", f"{m['annual_vol']:.2%}")
        with c3:
            metric_card("Max Drawdown", f"{m['max_drawdown']:.2%}",
                        f"peak {m['peak_date']} → trough {m['trough_date']}")
        with c4:
            metric_card("Latest Price", f"{m['latest_price']:.2f}")

        st.markdown("")
        tab1, tab2 = st.tabs(["Rolling Volatility", "Price & Drawdown"])

        with tab1:
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=m["rolling_vol"].index, y=m["rolling_vol"],
                mode="lines", name=f"{window}-period rolling vol",
                line=dict(color="#2563eb", width=2),
                fill="tozeroy", fillcolor="rgba(37, 99, 235, 0.08)",
            ))
            fig.update_layout(
                height=420, margin=dict(l=10, r=10, t=30, b=10),
                plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                xaxis=dict(title="Date", gridcolor="#f3f4f6"),
                yaxis=dict(title="Annualized Volatility", tickformat=".0%", gridcolor="#f3f4f6"),
                hovermode="x unified",
                font=dict(family="Inter, sans-serif", color="#374151"),
            )
            st.plotly_chart(fig, use_container_width=True)

        with tab2:
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(
                x=df.index, y=df["Adj Close"],
                mode="lines", name="Adj Close",
                line=dict(color="#111827", width=1.8),
            ))
            fig2.add_vrect(
                x0=m["peak_date"], x1=m["trough_date"],
                fillcolor="#dc2626", opacity=0.12, line_width=0,
                annotation_text=f"Max DD {m['max_drawdown']:.1%}",
                annotation_position="top left",
                annotation_font_color="#dc2626",
            )
            fig2.update_layout(
                height=420, margin=dict(l=10, r=10, t=30, b=10),
                plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                xaxis=dict(title="Date", gridcolor="#f3f4f6"),
                yaxis=dict(title="Adjusted Close Price", gridcolor="#f3f4f6"),
                hovermode="x unified",
                font=dict(family="Inter, sans-serif", color="#374151"),
            )
            st.plotly_chart(fig2, use_container_width=True)

    except FileNotFoundError as e:
        st.error(str(e))
    except Exception as e:
        st.error(f"Error: {e}")


# =====================================================================
# VIEW 2: COMPARE TWO COMPANIES
# =====================================================================
elif view == "Compare Two":
    col_a, col_b = st.columns(2)
    with col_a:
        t1 = st.selectbox(
            "Company A", tickers,
            format_func=lambda t: f"{name_map.get(t, t)} ({t})",
            key="t1",
        )
    with col_b:
        default_b = 1 if len(tickers) > 1 else 0
        t2 = st.selectbox(
            "Company B", tickers,
            format_func=lambda t: f"{name_map.get(t, t)} ({t})",
            key="t2",
            index=default_b,
        )

    if t1 == t2:
        st.warning("Please select two different companies.")
        st.stop()

    try:
        df1 = load_stock(t1, market, interval, start=start_str, end=end_str)
        df2 = load_stock(t2, market, interval, start=start_str, end=end_str)

        if len(df1) < window or len(df2) < window:
            st.warning("One of the tickers has too few rows for this window.")
            st.stop()

        m1 = compute_metrics(df1, interval, window)
        m2 = compute_metrics(df2, interval, window)

        st.markdown("### Side-by-side comparison")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**{name_map.get(t1, t1)}** · `{t1}`")
            metric_card("Annualized Return", f"{m1['annual_return']:.2%}")
            st.markdown("")
            metric_card("Annualized Volatility", f"{m1['annual_vol']:.2%}")
            st.markdown("")
            metric_card("Max Drawdown", f"{m1['max_drawdown']:.2%}",
                        f"peak {m1['peak_date']} → trough {m1['trough_date']}")
        with c2:
            st.markdown(f"**{name_map.get(t2, t2)}** · `{t2}`")
            metric_card("Annualized Return", f"{m2['annual_return']:.2%}")
            st.markdown("")
            metric_card("Annualized Volatility", f"{m2['annual_vol']:.2%}")
            st.markdown("")
            metric_card("Max Drawdown", f"{m2['max_drawdown']:.2%}",
                        f"peak {m2['peak_date']} → trough {m2['trough_date']}")

        st.markdown("")
        # Normalized price comparison
        fig = go.Figure()
        for df, name, color in [
            (df1, name_map.get(t1, t1), "#2563eb"),
            (df2, name_map.get(t2, t2), "#dc2626"),
        ]:
            norm = df["Adj Close"] / df["Adj Close"].iloc[0] * 100
            fig.add_trace(go.Scatter(
                x=norm.index, y=norm, mode="lines",
                name=name, line=dict(color=color, width=2),
            ))
        fig.update_layout(
            title="Normalized Price (both start at 100)",
            height=420, margin=dict(l=10, r=10, t=40, b=10),
            plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
            xaxis=dict(title="Date", gridcolor="#f3f4f6"),
            yaxis=dict(title="Indexed Price", gridcolor="#f3f4f6"),
            hovermode="x unified",
            font=dict(family="Inter, sans-serif", color="#374151"),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Rolling volatility comparison
        fig2 = go.Figure()
        for m, name, color in [
            (m1, name_map.get(t1, t1), "#2563eb"),
            (m2, name_map.get(t2, t2), "#dc2626"),
        ]:
            fig2.add_trace(go.Scatter(
                x=m["rolling_vol"].index, y=m["rolling_vol"], mode="lines",
                name=name, line=dict(color=color, width=2),
            ))
        fig2.update_layout(
            title=f"{window}-period Rolling Annualized Volatility",
            height=420, margin=dict(l=10, r=10, t=40, b=10),
            plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
            xaxis=dict(title="Date", gridcolor="#f3f4f6"),
            yaxis=dict(title="Annualized Volatility", tickformat=".0%", gridcolor="#f3f4f6"),
            hovermode="x unified",
            font=dict(family="Inter, sans-serif", color="#374151"),
        )
        st.plotly_chart(fig2, use_container_width=True)

    except Exception as e:
        st.error(f"Error: {e}")


# =====================================================================
# VIEW 3: COMPARE BY INDUSTRY
# =====================================================================
elif view == "Compare by Industry":
    industries = sorted(set(industry_map.values()))
    selected_industry = st.selectbox("Select industry", industries)

    group_tickers = [t for t in tickers if industry_map[t] == selected_industry]
    st.caption(f"{len(group_tickers)} tickers in **{selected_industry}**")

    rows = []
    for t in group_tickers:
        try:
            df = load_stock(t, market, interval, start=start_str, end=end_str)
            if len(df) < window:
                continue
            m = compute_metrics(df, interval, window)
            rows.append({
                "Ticker": t,
                "Company": name_map.get(t, t),
                "Annual Return": m["annual_return"],
                "Annual Volatility": m["annual_vol"],
                "Max Drawdown": m["max_drawdown"],
            })
        except Exception:
            continue

    if not rows:
        st.warning("No tickers in this industry had enough data.")
        st.stop()

    comp = pd.DataFrame(rows)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=comp["Annual Volatility"],
        y=comp["Annual Return"],
        mode="markers+text",
        text=comp["Ticker"],
        textposition="top center",
        textfont=dict(size=11, color="#374151"),
        marker=dict(
            size=14,
            color=comp["Max Drawdown"],
            colorscale="RdYlGn",
            showscale=True,
            colorbar=dict(title="Max DD", tickformat=".0%"),
            line=dict(width=1, color="#111827"),
        ),
        hovertemplate=(
            "<b>%{text}</b><br>"
            "Volatility: %{x:.1%}<br>"
            "Return: %{y:.1%}<extra></extra>"
        ),
    ))
    fig.update_layout(
        title=f"{selected_industry} — Risk-Return",
        height=500, margin=dict(l=10, r=10, t=40, b=10),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        xaxis=dict(title="Annualized Volatility", tickformat=".0%", gridcolor="#f3f4f6"),
        yaxis=dict(title="Annualized Return", tickformat=".0%",
                   gridcolor="#f3f4f6", zeroline=True, zerolinecolor="#e5e7eb"),
        font=dict(family="Inter, sans-serif", color="#374151"),
    )
    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(
        comp.sort_values("Annual Return", ascending=False)
            .style.format({
                "Annual Return": "{:.2%}",
                "Annual Volatility": "{:.2%}",
                "Max Drawdown": "{:.2%}",
            }),
        use_container_width=True,
        hide_index=True,
    )