import streamlit as st
import pandas as pd
from sqlalchemy import create_engine
from urllib.parse import quote_plus

@st.cache_resource
def get_engine():
    db = st.secrets["mysql"]

    password = quote_plus(db["password"])

    connection_string = (
        f"mysql+pymysql://{db['username']}:{password}"
        f"@{db['host']}:{db['port']}/{db['database']}"
    )

    return create_engine(connection_string)

def load_data(query):
    engine = get_engine()
    return pd.read_sql(query, engine)
