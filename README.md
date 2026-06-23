# Smart Grid Energy App

Smart Grid Energy App is a simulation and monitoring platform for a smart electrical grid. It combines a FastAPI backend with a Streamlit dashboard to manage zones, devices, energy usage, solar production, battery storage, and system performance.

## Features

- User authentication
- Zone and device management
- Energy consumption simulation
- Solar production and battery monitoring
- Interactive Streamlit dashboard
- FastAPI backend with documented API endpoints

## Tech Stack

- Python
- FastAPI
- Streamlit
- SQLAlchemy
- SQLite
- Plotly

## Project Structure

```text
smart-grid-energy-app/
|-- backend/
|   `-- app/
|       |-- api/
|       |-- core/
|       |-- models/
|       |-- schemas/
|       `-- services/
|-- ui/
|   `-- streamlit_app.py
|-- .streamlit/
|   `-- config.toml
`-- .gitignore
```

## Run the Project

The app runs as two processes:

1. FastAPI backend on port `8000`
2. Streamlit UI on port `8501`

### Backend

Open a first terminal:

```bash
cd "/c/Users/User/Desktop/enetcom 26/proj1/backend"
PYTHONPATH="/c/Users/User/Desktop/enetcom 26/proj1/.venv/Lib/site-packages:/c/Users/User/Desktop/enetcom 26/proj1/backend" /c/Users/User/Desktop/enetcom\ 26/proj1/.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend

Open a second terminal:

```bash
cd "/c/Users/User/Desktop/enetcom 26/proj1"
PYTHONPATH="/c/Users/User/Desktop/enetcom 26/proj1/.venv/Lib/site-packages:/c/Users/User/Desktop/enetcom 26/proj1/backend" /c/Users/User/Desktop/enetcom\ 26/proj1/.venv/Scripts/python.exe -m streamlit run ui/streamlit_app.py --server.port 8501 --server.headless true
```

### Access

- Streamlit UI: `http://127.0.0.1:8501`
- FastAPI docs: `http://127.0.0.1:8000/docs`

## Notes

- The local SQLite database file is ignored from git.
- The local virtual environment is ignored from git.
- Log files and Python cache files are ignored from git.
