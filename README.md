# Ventilator Sim

Simulador de ventilação mecânica para educação médica.
5 casos clínicos: SDRA, DPOC, TCE, Pós-op, Asma grave.

## Como rodar

```bash
git clone <repo>
cd ventilator-sim
docker-compose up
```

Abrir **http://localhost:3000**

## Sem Docker (dev)

```bash
# Terminal 1 — backend
cd backend
pip install -r requirements.txt
uvicorn main:app --reload

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```
