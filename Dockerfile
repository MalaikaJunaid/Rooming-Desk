FROM python:3.12-slim
WORKDIR /desk
ENV PUBLIC_DEMO=true PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd -m desk
COPY app.py .
COPY rooming rooming
COPY integrations integrations
COPY ui ui
COPY .streamlit .streamlit
USER desk
EXPOSE 8501
CMD ["python","-m","streamlit","run","app.py","--server.address","0.0.0.0","--server.port","8501"]
