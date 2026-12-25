# Owner-only persistent demo

Use a dedicated single-user Linux machine you control. Run the actual FastAPI process on loopback with a persistent local disk. Access it through an authenticated SSH tunnel. Static hosting cannot run the workers or retain SQLite state.

## On the host

Use a non-root account with no provider configuration or credentials. Check out the reviewed commit in a private directory. Install Python 3.12, Node and npm first.

    umask 077
    python3.12 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    npm ci --ignore-scripts --no-audit --no-fund
    mkdir -p "$HOME/.local/state/agent-office"
    unset OFFICE_CODEX_ENABLED ESSAY_LOCAL_MODEL AGENT_LAB_LOCAL_MODEL
    .venv/bin/python app.py --db "$HOME/.local/state/agent-office/office.db"

For unattended operation use one supervised process with the same working directory, arguments and restrictive permissions. Keep the database outside the checkout. Stop the app before backing up the entire state directory. Treat it as plaintext. Use only synthetic notes for demonstrations.

## On your computer

Use a verified SSH host key and owner-only key authentication. Replace the account and hostname with your existing approved host.

    ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8767:127.0.0.1:8767 owner@your-host

Go to http://127.0.0.1:8767/ on a trusted single-user device. Create a room, approve a synthetic task, restart the service with the same database and confirm the approved download remains available. Close the tunnel after use.

Keep port 8767 closed to inbound traffic. The app has no login or tenant separation. Other local processes may access loopback. Do not share the machine, expose the port, add a public tunnel or mount a real Codex home for this demo. Review identity, network controls, backups and cost before provisioning anything. No host is deployed by this guide.
