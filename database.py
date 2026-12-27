import pandas as pd
import streamlit as st

@st.cache_data
def load_data(filename):
    return pd.read_csv(filename)

def load_orders():
    return load_data("Zippto_Final_Orders.csv")

def load_customers():
    return load_data("customers.csv")

def load_stores():
    return load_data("stores.csv")

def load_riders():
    return load_data("riders.csv")

def load_experiment():
    return load_data("experiment_assignment.csv")

def load_rider_cost():
    return load_data("cost_rider_by_hour.csv")
