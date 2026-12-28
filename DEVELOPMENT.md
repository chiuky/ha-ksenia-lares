# Ambiente di sviluppo

Il repository supporta due modalità: Dev Container e sviluppo direttamente
sull'host. In entrambe Home Assistant usa `config/`, la stessa integrazione
locale (`custom_components/ksenia_lares`) e i pacchetti Python dichiarati in
`requirements.txt`. La cartella `config/custom_components` è un link alla
cartella dell'integrazione nel repository.

## Dev Container

1. Installa Docker e l'estensione VS Code **Dev Containers**.
2. Apri il repository in VS Code e scegli **Reopen in Container**.
3. Attendi il completamento della creazione: la build esegue `script/bootstrap`
   in `/home/vscode/.local/ha-venv`. Alla creazione del container,
   `script/setup --skip-bootstrap` verifica le dipendenze e installa l'hook
   Git. Se cambi i requisiti, esegui `script/setup` o ricostruisci l'immagine.
4. Seleziona in Run and Debug **Home Assistant (virtualenv)** e avvia con F5,
   oppure esegui il task **Home Assistant: Run locally**.

Le estensioni Python, Pylance, Debugpy, Ruff, Home Assistant, YAML, GitLens e
GitHub Pull Requests vengono installate nel container. Il port 8123 è esposto
da VS Code; Home Assistant si apre su <http://localhost:8123>.

## Sviluppo sull'host

Prerequisiti: Python 3.12 o superiore (compatibile con i requisiti Home
Assistant), VS Code con le estensioni consigliate, e `uv` (consigliato) o pip.

1. Apri il repository direttamente sull'host.
2. Esegui `script/setup`. Crea `.venv` se assente e installa i pacchetti di
   sviluppo da `requirements.txt` nell'ambiente virtuale.
3. In VS Code seleziona `${workspaceFolder}/.venv/bin/python` se non è già
   rilevato automaticamente.
4. Avvia Home Assistant con **Home Assistant (virtualenv)** (F5) oppure il
   task **Home Assistant: Run locally**. Il launcher usa `.venv` e la stessa
   cartella `config/` utilizzata dal container.

Per fermare Home Assistant, usa Stop in VS Code o Ctrl+C nel terminale. Le
impostazioni di sviluppo, le estensioni e i task di lint/test sono mantenuti nel
repository; le impostazioni del container selezionano invece il suo virtualenv.

Se una vecchia installazione del progetto richiede ancora `async-timeout`,
il setup la aggiorna in modalità modificabile dal checkout corrente.
Nelle nuove installazioni
Home Assistant carica direttamente l'integrazione da `config/custom_components`.
Il setup esegue `uv pip check` per segnalare eventuali conflitti.

## Run e debug

- **Run:** task `Home Assistant: Run locally`; avvia `script/run-homeassistant`
  con il Python del virtualenv attivo o con `.venv` sull'host.
- **Debug:** configurazione `Home Assistant (virtualenv)`; avvia il modulo
  Home Assistant in Debugpy con `--debug` e `config/` come directory di
  configurazione. Il debugger usa l'interprete Python selezionato in VS Code.
- **Test/lint:** le configurazioni pytest e le task Ruff usano l'interprete
  selezionato, così funzionano sia con `.venv` host sia con il virtualenv del
  container.

## Hook Git e cambio di ambiente

Esegui `script/setup` una volta sul Mac o sull'host Linux. Il Dev Container
lo esegue alla creazione. A ogni commit l'hook condiviso usa il Python di
`HA_VENV` nel container e di `.venv` sull'host, anche da VS Code senza
attivare il virtualenv nel terminale. Se usi un ambiente personalizzato,
imposta `HA_VENV` anche nel processo che avvia Git.

Se compare `` `pre-commit` not found `` o hai eseguito `pre-commit install`
manualmente, riesegui `script/setup` per ripristinare l'hook condiviso.

Home Assistant usa anche il binario FFmpeg. Sul Mac installalo con `brew
install ffmpeg`; il container di sviluppo lo installa già durante la build.
Per le snapshot delle camere installa anche `jpeg-turbo` con `brew install
jpeg-turbo`; il container include già la libreria equivalente.

## Pro e contro

| Modalità | Pro | Contro |
| --- | --- | --- |
| Dev Container | Ambiente Linux riproducibile, dipendenze native e toolchain preinstallati; riduce le differenze tra sviluppatori. | Richiede Docker e più risorse; avvio/build iniziale più lento; l'IDE opera nel container. |
| Host + virtualenv | Avvio rapido dopo il setup, accesso diretto ai file e strumenti locali, nessun Docker necessario per Home Assistant. | Dipendenze native e versione Python dipendono dal sistema host; possibili differenze rispetto a Linux/container. |

Entrambe le modalità condividono la directory di configurazione Home Assistant.
Non avviarle contemporaneamente sullo stesso `config/`: Home Assistant mantiene
un lock e SQLite non è pensato per due istanze concorrenti sulla stessa
configurazione.
