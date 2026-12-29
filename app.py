import re
import textwrap
import unicodedata

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Catálogo de Librería Personal", page_icon="📚",
                   layout="wide", initial_sidebar_state="expanded")

VACIOS = ["", "-", "nan", "none"]


def tiene_valor(x):
    return str(x).strip().lower() not in VACIOS


def normalizar(texto):
    """Minúsculas y sin tildes, para que 'fotografia' encuentre 'Fotografía'."""
    t = unicodedata.normalize("NFKD", str(texto).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def origen_csv():
    """Hoja publicada de Google Sheets si está configurada; si no, el CSV del repositorio."""
    try:
        return st.secrets["CSV_URL"]
    except Exception:
        return "Catalogo_Estructurado.csv"


def leer_csv():
    """Intenta la hoja publicada; si falla, avisa y usa el CSV del repositorio."""
    origen = origen_csv().strip()
    if origen.startswith("http"):
        try:
            df = pd.read_csv(origen)
            if str(df.columns[0]).lstrip().startswith("<"):
                raise ValueError("el enlace devuelve una página web, no un CSV")
            return df
        except Exception as e:
            st.warning("No pude leer la hoja de Sheets; uso el archivo del repositorio. "
                       f"Revisa que CSV_URL termine en output=csv. Detalle: {type(e).__name__}")
    try:
        return pd.read_csv("Catalogo_Estructurado.csv")
    except Exception as e:
        st.error("El archivo Catalogo_Estructurado.csv del repositorio no se puede leer. "
                 f"Detalle: {e}")
        st.stop()


@st.cache_data(ttl=300)  # vuelve a leer la hoja cada 5 minutos
def load_data():
    df = leer_csv()
    df.columns = df.columns.str.strip()

    df = df.loc[:, ~df.columns.duplicated()]

    mapa = {}
    for col in df.columns:
        c = col.lower().replace("_", "").replace("-", "").replace(" ", "")
        if (c.startswith("id") and not c.startswith("idioma")) or "codigo" in c or "código" in c:
            mapa[col] = "ID_Libro"
        elif "sinopsis" in c:
            mapa[col] = "Sinopsis"
        elif "opinion" in c or "opinión" in c or "reseña" in c or "curatorial" in c:
            mapa[col] = "Opinion"
        elif "categoria" in c or "categoría" in c or "tematica" in c or "temática" in c:
            mapa[col] = "Categoria_Principal"
        elif "tipo" in c or "documento" in c:
            mapa[col] = "Tipo_Documento"
        elif "titulo" in c or "título" in c or "nombre" in c:
            mapa[col] = "Titulo"
        elif "autor" in c:
            mapa[col] = "Autor-a"
        elif "año" in c or "anio" in c or "date" in c:
            mapa[col] = "Año"
        elif "preview" in c or "previsualizac" in c or "vista" in c:
            mapa[col] = "Link_Previsualizacion"
        elif "descarga" in c or "link" in c or "enlace" in c:
            mapa[col] = "Link_Descarga"
        elif "enfoque" in c:
            mapa[col] = "Enfoque_Especifico"
        elif "etiqueta" in c or "tag" in c:
            mapa[col] = "Etiquetas"
    # Cada nombre estándar se asigna a UNA sola columna.
    # Si una columna ya se llama exactamente así, tiene prioridad.
    usados = set(df.columns) & set(mapa.values())
    renombrar = {}
    for col, destino in mapa.items():
        if destino not in usados:
            renombrar[col] = destino
            usados.add(destino)
    df = df.rename(columns=renombrar)

    for c in ["ID_Libro", "Categoria_Principal", "Tipo_Documento", "Titulo", "Autor-a",
              "Año", "Link_Previsualizacion", "Link_Descarga", "Enfoque_Especifico",
              "Etiquetas", "Sinopsis", "Opinion"]:
        if c not in df.columns:
            df[c] = "-"

    df["Año_Clean"] = pd.to_numeric(df["Año"], errors="coerce")
    return df


def url_visor(url):
    """Convierte cualquier enlace de archivo de Drive al formato /preview."""
    if "drive.google.com" in url:
        m = re.search(r"/d/([\w-]+)", url) or re.search(r"[?&]id=([\w-]+)", url)
        if m:
            return f"https://drive.google.com/file/d/{m.group(1)}/preview"
    return url


df = load_data()


# ---------------- Página 1: búsqueda ----------------
def pagina_busqueda():
    st.sidebar.title("📚 Filtros de búsqueda")

    cats = sorted(str(x) for x in df["Categoria_Principal"].dropna().unique() if tiene_valor(x))
    tipos = sorted(str(x) for x in df["Tipo_Documento"].dropna().unique() if tiene_valor(x))
    cat = st.sidebar.selectbox("Temática / Categoría:", ["Todas"] + cats, key="f_cat")
    tipo = st.sidebar.selectbox("Tipo de documento:", ["Todos"] + tipos, key="f_tipo")

    anios = df["Año_Clean"].dropna()
    rango = None
    if not anios.empty and anios.min() < anios.max():
        lo, hi = int(anios.min()), int(anios.max())
        st.session_state.setdefault("f_anios", (lo, hi))
        rango = st.sidebar.slider("Año de publicación:", lo, hi, key="f_anios")

    st.sidebar.markdown("---")
    st.sidebar.subheader("🔑 Solicitar descarga")
    codigo = st.sidebar.text_input("Código del libro:", placeholder="LIB-xxx").strip().upper()
    if st.sidebar.button("Obtener enlace de descarga"):
        match = df[df["ID_Libro"].astype(str).str.strip().str.upper() == codigo]
        if not codigo:
            st.sidebar.warning("Ingresa un código.")
        elif match.empty:
            st.sidebar.error("Código no encontrado. Verifica en la lista.")
        else:
            libro = match.iloc[0]
            st.sidebar.success(f"**{libro['Titulo']}**")
            if tiene_valor(libro["Link_Descarga"]):
                st.sidebar.link_button("📥 Descargar archivo", str(libro["Link_Descarga"]).strip())
            else:
                st.sidebar.info("Este título aún no tiene enlace de descarga.")

    st.title("📖 Catálogo Digital de Archivo y Lectura")
    st.caption("Explora, previsualiza en línea y solicita acceso a títulos en formato digital.")
    q = st.text_input("🔎 Buscar por palabras clave (título, autor, tema):",
                      placeholder="Ej. Bresson, Urbanismo, Foucault...", key="f_texto")

    res = df
    if cat != "Todas":
        res = res[res["Categoria_Principal"].astype(str) == cat]
    if tipo != "Todos":
        res = res[res["Tipo_Documento"].astype(str) == tipo]
    if rango:
        res = res[res["Año_Clean"].isna() | res["Año_Clean"].between(*rango)]
    palabras = normalizar(q).split()
    if palabras:
        campos = ["ID_Libro", "Titulo", "Autor-a", "Categoria_Principal",
                  "Enfoque_Especifico", "Etiquetas", "Sinopsis", "Opinion"]

        def coincide(fila):
            texto = normalizar(" ".join(str(v) for v in fila if tiene_valor(v)))
            return all(p in texto for p in palabras)  # todas, en cualquier orden

        res = res[res[campos].apply(coincide, axis=1).astype(bool)]

    st.metric("Libros encontrados", len(res))
    if res.empty:
        st.warning("No hay publicaciones con esos filtros. Prueba quitando alguno.")
        return

    for idx, row in res.iterrows():
        with st.container(border=True):
            st.caption(f"`{row['ID_Libro']}` {row['Categoria_Principal']} ({row['Tipo_Documento']})")
            st.subheader(str(row["Titulo"]))
            st.write(f"**Autor(a):** {row['Autor-a']} | **Año:** {row['Año']}")
            if tiene_valor(row["Sinopsis"]):
                st.write(textwrap.shorten(str(row["Sinopsis"]), width=280, placeholder="…"))
            if tiene_valor(row["Opinion"]):
                corta = textwrap.shorten(str(row["Opinion"]), width=200, placeholder="…")
                st.info(corta, icon="💬")
            if tiene_valor(row["Etiquetas"]):
                st.caption(f"🏷️ {row['Etiquetas']}")
            if tiene_valor(row["Link_Previsualizacion"]):
                if st.button("👁️ Leer", key=f"leer_{idx}"):
                    st.session_state["libro_id"] = str(row["ID_Libro"])
                    st.switch_page(lectura)
            else:
                st.caption("Vista previa no disponible")


# ---------------- Página 2: lectura ----------------
def pagina_lectura():
    libro_id = st.session_state.get("libro_id") or st.query_params.get("libro")
    match = df[df["ID_Libro"].astype(str) == str(libro_id)]

    if st.button("Volver a la búsqueda"):
        st.switch_page(busqueda)
    if match.empty:
        st.info("Elige un libro en la página de búsqueda y pulsa «Leer».")
        return

    row = match.iloc[0]
    st.query_params["libro"] = str(row["ID_Libro"])  # permite compartir el enlace
    st.title(str(row["Titulo"]))
    st.write(f"**Autor(a):** {row['Autor-a']} | **Año:** {row['Año']} | `{row['ID_Libro']}`")
    if tiene_valor(row["Sinopsis"]):
        st.write(str(row["Sinopsis"]))
    if tiene_valor(row["Opinion"]):
        st.info(str(row["Opinion"]), icon="💬")

    if not tiene_valor(row["Link_Previsualizacion"]):
        st.info("Este título no tiene vista previa.")
        return
    url = str(row["Link_Previsualizacion"]).strip()
    st.link_button("📱 Abrir en pantalla completa", url_visor(url))
    components.iframe(url_visor(url), height=600, scrolling=True)


busqueda = st.Page(pagina_busqueda, title="Búsqueda", icon="🔎", default=True)
lectura = st.Page(pagina_lectura, title="Lectura", icon="📖")

# Conserva los filtros al ir a Lectura y volver
for clave in ["f_cat", "f_tipo", "f_anios", "f_texto"]:
    if clave in st.session_state:
        st.session_state[clave] = st.session_state[clave]

st.navigation([busqueda, lectura]).run()
