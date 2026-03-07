# PvP Microservice Final Submission

Use `PVP_README.md` for the full setup guide, endpoint documentation, testing steps, Docker steps, and CI details.

Quick local run from the project root:
1. python -m venv .venv
2. source .venv/bin/activate
3. pip install -r requirements-dev.txt
4. export PYTHONPATH=.
5. export DATABASE_URL=sqlite+pysqlite:///./pvp_service.db
6. export BATTLE_URL=http://localhost:8003
7. uvicorn services.pvp.main:app --host 0.0.0.0 --port 8005

Correct Docker build from the project root:
`docker build -f services/pvp/Dockerfile -t pvp-service .`
