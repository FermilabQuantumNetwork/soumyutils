import pandas as pd
from sqlalchemy import create_engine, text

HOST="127.0.0.1"
USER="root"
PASSWORD="newpassword"
DB="INQNET_GUI"
TABLE="TAB117_12_2025_10_10_48"

engine = create_engine(f"mysql+pymysql://{USER}:{PASSWORD}@{HOST}/{DB}")

query = text(f"SELECT * FROM `{TABLE}`;")

with engine.connect() as conn:
    df = pd.read_sql(query, conn)
print(df.head())


