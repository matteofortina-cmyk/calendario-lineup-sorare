# Calendario lineup Sorare

Pagina per scegliere le squadre da schierare e pianificare gli step. Campionati: Premier League, Liga spagnola, Bundesliga, Ligue 1, Liga portoghese.

## Come funziona
- `scripts/aggiorna.py` scarica risultati e orari da [football-data.org](https://www.football-data.org) (piano gratuito) e riscrive `site/data/partite.json`.
- Il workflow `.github/workflows/aggiorna.yml` lo lancia due volte al giorno (6:23 e 22:47 UTC) e **a richiesta**.
- La pagina legge i dati direttamente da questo repository, che per questo deve essere pubblico. Netlify ripubblica solo se cambia la pagina: i commit dei dati non consumano crediti.
- `site/index.html` funziona anche aperto da solo sul computer: se c'è rete legge gli stessi dati.

## Aggiornamento a richiesta
- Da GitHub: scheda Actions, "Aggiorna risultati e orari", "Run workflow".
- Via API: `POST /repos/{owner}/{repo}/actions/workflows/aggiorna.yml/dispatches` con corpo `{"ref":"main"}`.
- Sul computer: `FOOTBALL_DATA_TOKEN=... python3 scripts/aggiorna.py`

## Configurazione
Secret GitHub `FOOTBALL_DATA_TOKEN`: chiave gratuita di football-data.org. Senza chiave il workflow non cambia nulla e lo segnala.

## Dati
`site/data/partite.json`, per campionato: `r` risultati (`CASA-TRASFERTA`: gol), `orari` (data e ora italiana, ora vuota se da definire).
`correzioni` vince sugli orari scaricati, per esempio `{"ENG":{"LEE-EVE":["2027-01-01","21:00"]}}`, e lo script non la tocca.

Squadre e piani non passano di qui: restano nel browser di chi usa la pagina, con Esporta e Importa per spostarli.
