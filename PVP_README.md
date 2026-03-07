# PvP Service Manual and Interface Documentation

## Purpose
This service implements user story 7 for Legends of Sword and Wand.

It supports:
1. sending a PvP invite to a registered player
2. validating that both players have at least one saved party
3. accepting an invite and launching a remote PvP battle
4. completing the invite after the battle finishes
5. updating league standings with wins and losses

This matches the requirements that the invited username must be registered, both players must have at least one saved party, both choose one saved party on accept, and the result updates player stats and league standings.

## Architecture choice
This service is stateless.
Persistent data is stored in the database.
Battle execution is delegated to the remote Battle service over HTTP.

## Project structure
.
├── PVP_README.md
├── requirements-dev.txt
├── .github/workflows/pvp-ci.yml
├── shared/legends/
├── services/pvp/
│   ├── main.py
│   ├── requirements.txt
│   └── Dockerfile
└── tests/test_pvp_service.py

## About the shared directory
The root `shared/legends` package is the source of truth used by the service when running locally from the project root and when building Docker from the project root.

Some larger group repos may also contain a duplicate `services/pvp/shared` directory for service scoped builds. That duplicate is not required for this package and should not be deleted from the larger group repo unless the whole team agrees, because other services may still depend on that layout.

## Environment variables
1. DATABASE_URL
2. BATTLE_URL

Example:
DATABASE_URL=postgresql+psycopg://legends:legends@localhost:5432/legends
BATTLE_URL=http://localhost:8003

For tests and local quick runs you can use SQLite:
DATABASE_URL=sqlite+pysqlite:///./pvp_service.db

## Run locally from project root
1. python -m venv .venv
2. source .venv/bin/activate
3. pip install -r requirements-dev.txt
4. export PYTHONPATH=.
5. export DATABASE_URL=sqlite+pysqlite:///./pvp_service.db
6. export BATTLE_URL=http://localhost:8003
7. uvicorn services.pvp.main:app --host 0.0.0.0 --port 8005

Open docs at:
http://localhost:8005/docs

## Correct Docker build and run
Build from the project root:
`docker build -f services/pvp/Dockerfile -t pvp-service .`

Run:
`docker run -p 8005:8005 -e DATABASE_URL=postgresql+psycopg://legends:legends@host.docker.internal:5432/legends -e BATTLE_URL=http://host.docker.internal:8003 pvp-service`

Why this build command matters:
The service imports from the root `shared` package, so Docker must build from the project root so both `services/pvp` and `shared` are included in the build context.

## Automated tests
Run from the project root:
`PYTHONPATH=. pytest -q`

## Endpoints

### 1. GET /health
Purpose: health check
Method: GET
Input: none
Output:
{
  "ok": true,
  "service": "pvp"
}

### 2. POST /pvp/invite
Purpose: create a pending invite
Method: POST
Input JSON:
{
  "from_user": "alice",
  "to_user": "bob"
}
Success output:
{
  "invite_id": "uuid",
  "status": "pending"
}
Possible errors:
400 if inviting self or if both players do not each have at least one saved party
404 if inviter or invitee does not exist
409 if a pending invite already exists

### 3. GET /pvp/invites/{username}
Purpose: list pending invites for a user
Method: GET
Path input: username
Output:
[
  {
    "invite_id": "uuid",
    "from_user": "alice",
    "status": "pending"
  }
]

### 4. POST /pvp/accept/{invite_id}
Purpose: accept an invite and launch a remote battle
Method: POST
Path input: invite_id
Input JSON:
{
  "to_user": "bob",
  "party_a_id": "party_alice_1",
  "party_b_id": "party_bob_2"
}
Success output:
{
  "invite_id": "uuid",
  "battle_id": "battle_uuid",
  "status": "active"
}
Possible errors:
403 if the wrong user tries to accept
404 if the invite or a party does not exist
400 if parties are not saved or ownership is wrong
409 if invite is no longer pending
502 if the remote battle service fails

### 5. POST /pvp/complete/{invite_id}
Purpose: finalize a PvP invite after the battle has finished and update league standings
Method: POST
Path input: invite_id
Input JSON:
{
  "username": "alice"
}
Success output:
{
  "ok": true,
  "winner": "alice",
  "loser": "bob"
}
Possible errors:
403 if non participant attempts completion
404 if invite or battle does not exist
400 if battle is not finished or winner is invalid
409 if invite is not active

### 6. GET /league
Purpose: show league standings
Method: GET
Input: none
Output:
[
  {
    "username": "bob",
    "wins": 5,
    "losses": 1
  },
  {
    "username": "alice",
    "wins": 5,
    "losses": 3
  }
]
Ordering rule:
1. more wins first
2. fewer losses next
3. username alphabetical as tie breaker

## Design notes
1. No gold or experience is awarded in PvP.
2. Battle state is owned by the Battle service.
3. Invite and league state are owned by the PvP service.
4. Data is persisted in the database so the service stays stateless.

## What is included for grading
1. full service implementation
2. interface documentation
3. unit tests
4. Docker image definition
5. CI pipeline
