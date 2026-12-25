# Installing CIO Control

For a person who does not write code, on macOS or Windows. Allow fifteen minutes the first time.
The French version follows the English one: [Version française](#installer-cio-control).

CIO Control runs on your computer only. It opens in your browser at `http://127.0.0.1:8765`, an address that only
your own computer can reach. There is no account and no sign-in, and no server receives your data:
**Systelia receives, stores and sees none of your data.** Your reviews are saved in the `workspace` folder, which you
can see and back up.

## 1. Check Python (version 3.11 or later)

**macOS.** Open *Terminal* (Applications → Utilities → Terminal), type the line below, then press Return:

```bash
python3 --version
```

**Windows.** Open *PowerShell* (Start menu → type "PowerShell"), type the line below, then press Enter:

```powershell
py --version
```

If the answer is `Python 3.11` or later (3.12, 3.13…), go to step 2. Otherwise, or if the command is not found,
install Python from [python.org/downloads](https://www.python.org/downloads/) (the large yellow button), open the
file you downloaded and follow the installer. **On Windows, tick "Add python.exe to PATH"** on the installer's first
screen. Then close the window and open a new one, and check again.

## 2. Get CIO Control

On the project's GitHub page, select **Code → Download ZIP**. Open the ZIP file: it gives a folder named
`cio-portfolio-briefing-agent` (sometimes followed by `-main`). Move that folder into your **Documents** folder and
rename it `cio-portfolio-briefing-agent` if needed.

## 3. Install, once

**macOS** (Terminal), one line at a time:

```bash
cd ~/Documents/cio-portfolio-briefing-agent
python3 -m venv .venv
.venv/bin/python -m pip install .
```

**Windows** (PowerShell), one line at a time:

```powershell
cd $HOME\Documents\cio-portfolio-briefing-agent
py -m venv .venv
.venv\Scripts\python -m pip install .
```

The last line downloads the few libraries CIO Control needs (this is the only time anything is downloaded) and ends
with `Successfully installed`.

## 4. Open CIO Control

**macOS:**

```bash
cd ~/Documents/cio-portfolio-briefing-agent
.venv/bin/cio-control serve
```

**Windows:**

```powershell
cd $HOME\Documents\cio-portfolio-briefing-agent
.venv\Scripts\cio-control serve
```

Your browser opens on CIO Control. Leave the Terminal or PowerShell window open while you work; to stop CIO Control,
go back to that window and press **Ctrl+C**. Next time, run only step 4.

CIO Control opens with a link that works once, within 2 minutes; it is also printed in the window
(`Open CIO Control: http://127.0.0.1:8765/#c=…`). The browser window it opens keeps a session: 30 minutes without
use, or 12 hours in all, end it, and so does stopping CIO Control. To open CIO Control again, or in another browser
window, run `cio-control open` in a second Terminal or PowerShell window. To close every open window's session at
once: `cio-control end-sessions`. Going to `http://127.0.0.1:8765` without that link shows only a notice: other
programs on this computer cannot use your workspace without the link.

To start without opening a browser window, add `--no-browser`: `cio-control serve --no-browser`, then open the link
printed in the window yourself.

## 5. Back up and check your reviews

```bash
.venv/bin/cio-control backup      # Windows: .venv\Scripts\cio-control backup
```

writes an archive such as `backups/cio-control-backup-20261208T090000Z.zip` next to `workspace`. Copy it to a safe
place you control (an encrypted drive, your institution's storage): it holds your reviews and decisions. To put an
archive back:

```bash
.venv/bin/cio-control restore backups/cio-control-backup-20261208T090000Z.zip
```

The restore checks every file and every register before writing anything. It refuses to replace a workspace that
already holds reviews unless you add `--force`; even then the current workspace is kept aside, not deleted.

`cio-control verify` checks every decision register and journal and names any review whose register was altered. The
same check runs each time CIO Control opens; a red band then names the review concerned, and every other review opens
as usual.

**Storage protections.** Every file of the workspace is created readable only by you (0600 files, 0700 folders on
macOS and Linux; on Windows, access for you, SYSTEM and Administrators only). A review is saved completely or not at
all: if a save is interrupted, nothing is listed and the partial folder stays in `reviews/.incoming-…` for diagnosis;
`cio-control verify` and the start-up message name it, and nothing removes it for you. A workspace created by an
earlier version keeps its old permissions until you run `cio-control verify --fix-permissions`, which prints each
change and deletes nothing. A restore is refused before anything is written if the archive would write more than
2 GiB (`--max-size` in MiB to change it), expands more than 200 times its size, needs more than the free space plus
10 %, or holds names that would collide on another system.

## Troubleshooting

| What you see | What it means and what to do |
| --- | --- |
| `command not found: python3` (macOS) or `'py' is not recognized` (Windows) | Python is not installed, or the window was opened before it was. Install it (step 1), close the window, open a new one. On Windows, reinstall and tick "Add python.exe to PATH". |
| `requires a different Python: 3.9.6 not in '>=3.11'`, or `--version` shows 3.10 or older | **Python is too old.** Install Python 3.12 from python.org (step 1). On macOS, then create the folder `.venv` again with the new version: `rm -rf .venv`, `python3.12 -m venv .venv`, and redo step 3. On Windows: `Remove-Item -Recurse .venv`, `py -3.12 -m venv .venv`, and redo step 3. |
| `Port 8765 is already in use` | **The port is taken.** CIO Control is probably already open in another window: run `cio-control open`, or close that window (Ctrl+C) and start again. If another program uses the port, choose another one: `cio-control serve --port 8766`, then open `http://127.0.0.1:8766`. |
| `cio-control: command not found` | Type the full path, as in step 4: `.venv/bin/cio-control serve` (macOS) or `.venv\Scripts\cio-control serve` (Windows), from the project folder (`cd` line first). |
| `No such file or directory` after `cd` | The folder is not where the line expects it. Check that it is in Documents and named exactly `cio-portfolio-briefing-agent`. |
| The browser does not open | Open `http://127.0.0.1:8765` yourself. |
| The page says `frontend/index.html not built` | The download is incomplete. Download the ZIP again (step 2). |
| A red band names a review at the top of the screen | A decision register or a journal of that review no longer matches its own fingerprints: it was edited outside CIO Control, or damaged. Run `cio-control verify` for the line concerned; put the review back from your last backup with `cio-control restore`. The other reviews are not affected. |
| `Restore refused: … already holds files` | You are restoring over a workspace that has reviews. Add `--force` to replace it; the current one is kept as `workspace.before-restore-<time>`. |
| `Restore refused: The archive is altered` | The archive no longer matches its manifest (damaged copy, edited file). Use another copy of the archive. Nothing was changed. |

Errors are written, without any figure, name or file content, to `workspace/logs/cio-control.log` (five files of
1 MB at most). You can send that file to whoever supports you: it holds no client data.

---

# Installer CIO Control

Pour une personne qui n’écrit pas de code, sous macOS ou Windows. Comptez quinze minutes la première fois.

CIO Control fonctionne uniquement sur votre ordinateur. Il s’ouvre dans votre navigateur à l’adresse
`http://127.0.0.1:8765`, que seul votre ordinateur peut joindre. Il n’y a ni compte ni connexion, et aucun serveur ne
reçoit vos données : **Systelia ne reçoit, ne stocke et ne voit aucune de vos données.** Vos revues sont enregistrées
dans le dossier `workspace`, que vous voyez et pouvez sauvegarder.

## 1. Vérifier Python (version 3.11 ou plus récente)

**macOS.** Ouvrez *Terminal* (Applications → Utilitaires → Terminal), tapez `python3 --version`, puis Entrée.
**Windows.** Ouvrez *PowerShell* (menu Démarrer → tapez « PowerShell »), tapez `py --version`, puis Entrée.

Si la réponse est `Python 3.11` ou plus récent, passez à l’étape 2. Sinon, ou si la commande est introuvable,
installez Python depuis [python.org/downloads](https://www.python.org/downloads/), ouvrez le fichier téléchargé et
suivez l’installation. **Sous Windows, cochez « Add python.exe to PATH »** sur le premier écran. Fermez ensuite la
fenêtre, ouvrez-en une nouvelle et vérifiez de nouveau.

## 2. Récupérer CIO Control

Sur la page GitHub du projet : **Code → Download ZIP**. Ouvrez le ZIP, placez le dossier
`cio-portfolio-briefing-agent` dans **Documents** (renommez-le ainsi s’il se termine par `-main`).

## 3. Installer, une seule fois

**macOS** (Terminal), une ligne à la fois :

```bash
cd ~/Documents/cio-portfolio-briefing-agent
python3 -m venv .venv
.venv/bin/python -m pip install .
```

**Windows** (PowerShell), une ligne à la fois :

```powershell
cd $HOME\Documents\cio-portfolio-briefing-agent
py -m venv .venv
.venv\Scripts\python -m pip install .
```

La dernière ligne télécharge les quelques bibliothèques nécessaires (seul téléchargement) et se termine par
`Successfully installed`.

## 4. Ouvrir CIO Control

macOS : `.venv/bin/cio-control serve` ; Windows : `.venv\Scripts\cio-control serve` (depuis le dossier du projet,
après la ligne `cd`). Le navigateur s’ouvre sur CIO Control. Laissez la fenêtre ouverte pendant le travail ; pour
arrêter, revenez-y et appuyez sur **Ctrl+C**. Les fois suivantes, seule l’étape 4 est nécessaire.

CIO Control s’ouvre avec un lien valable une seule fois, pendant 2 minutes ; il est aussi affiché dans la fenêtre
(`Open CIO Control: http://127.0.0.1:8765/#c=…`). La fenêtre de navigateur ouverte garde une session : 30 minutes
sans utilisation, 12 heures au total, ou l’arrêt de CIO Control y mettent fin. Pour rouvrir CIO Control, ou l’ouvrir
dans une autre fenêtre, lancez `cio-control open` dans une deuxième fenêtre de terminal. Pour fermer d’un coup les
sessions de toutes les fenêtres : `cio-control end-sessions`. Sans ce lien, `http://127.0.0.1:8765` n’affiche qu’un
avertissement : les autres programmes de l’ordinateur ne peuvent pas utiliser vos revues sans lui. Pour ne pas ouvrir
de fenêtre de navigateur, ajoutez `--no-browser` puis ouvrez vous-même le lien affiché.

## 5. Sauvegarder et vérifier vos revues

`cio-control backup` écrit une archive dans `backups/` à côté de `workspace` : copiez-la en lieu sûr, elle contient
vos revues et vos décisions. `cio-control restore <archive>` la remet en place après avoir vérifié chaque fichier et
chaque registre ; il refuse de remplacer un espace de travail qui contient des revues sans `--force`, et même alors
l’ancien est conservé à côté, jamais supprimé. `cio-control verify` vérifie tous les registres et nomme la revue
concernée en cas d’altération ; la même vérification a lieu à chaque ouverture (bandeau rouge, les autres revues
restent lisibles).

**Sauvegardes chiffrées et décisions signées (option, version non publiée).** Installez l’option `[secure]`
(`pip install -e '.[secure]'`). `cio-control encryption setup` chiffre ensuite chaque sauvegarde de cet espace. La clé
reste dans le trousseau du système, et un code de récupération s’affiche une seule fois. Gardez ce code hors de cet
ordinateur, à un endroit connu de deux personnes de l’institution. Systelia ne peut pas le retrouver. Sans la clé, aucune
sauvegarde n’est écrite, et jamais en clair à la place. Faites l’exercice de récupération une fois, puis deux fois par an :
`cio-control encryption verify-recovery --archive <archive>`. `cio-control signing …` fait signer chaque décision par
la personne, sur son propre compte (voir `docs/security/SEC-B2-C1-IMPLEMENTATION.md`). L’espace de travail lui-même
n’est pas chiffré : le chiffrement complet du disque reste nécessaire.

Chaque fichier de l’espace de travail est créé lisible par vous seul (0600 / 0700 ; sous Windows : vous, SYSTEM et
Administrateurs). Une revue est enregistrée entièrement ou pas du tout ; une sauvegarde interrompue reste dans
`reviews/.incoming-…`, signalée par `cio-control verify`, jamais supprimée automatiquement. Un espace créé par une
version antérieure garde ses droits jusqu’à `cio-control verify --fix-permissions`. Une restauration est refusée avant
toute écriture au-delà de 2 Gio (`--max-size`), d’un taux de 200:1, de l’espace libre plus 10 %, ou en cas de noms
qui entreraient en collision.

## Dépannage

| Ce que vous voyez | Ce que cela veut dire, et quoi faire |
| --- | --- |
| `command not found: python3` ou `'py' is not recognized` | Python n’est pas installé, ou la fenêtre a été ouverte avant. Installez-le (étape 1), puis ouvrez une nouvelle fenêtre. Sous Windows, réinstallez en cochant « Add python.exe to PATH ». |
| `requires a different Python: 3.9.6 not in '>=3.11'`, ou `--version` affiche 3.10 ou moins | **Python trop ancien.** Installez Python 3.12 (étape 1), recréez le dossier `.venv` avec cette version (`python3.12 -m venv .venv` sous macOS, `py -3.12 -m venv .venv` sous Windows, après avoir supprimé l’ancien `.venv`), puis refaites l’étape 3. |
| `Port 8765 is already in use` | **Port occupé.** CIO Control est sans doute déjà ouvert : lancez `cio-control open`, ou fermez l’autre fenêtre (Ctrl+C). Si un autre programme l’utilise : `cio-control serve --port 8766`, puis `http://127.0.0.1:8766`. |
| `cio-control: command not found` | Tapez le chemin complet de l’étape 4, depuis le dossier du projet. |
| Le navigateur ne s’ouvre pas | Ouvrez vous-même `http://127.0.0.1:8765`. |
| Un bandeau rouge nomme une revue | Un registre de cette revue ne correspond plus à ses empreintes (modifié hors de CIO Control, ou endommagé). `cio-control verify` donne la ligne ; remettez la revue depuis votre dernière sauvegarde. Les autres revues ne sont pas touchées. |
| `Restore refused: … already holds files` | Ajoutez `--force` pour remplacer ; l’espace actuel est conservé sous `workspace.before-restore-<heure>`. |
| `Restore refused: The archive is altered` | L’archive ne correspond plus à son manifeste : utilisez une autre copie. Rien n’a été modifié. |

Les erreurs sont écrites, sans aucun chiffre, nom ni contenu de fichier, dans `workspace/logs/cio-control.log`
(cinq fichiers de 1 Mo au plus) ; ce fichier peut être transmis à qui vous assiste : il ne contient aucune donnée
client.


## Workspace location for a standard installation

The standard non-editable installation keeps reviews in:

- macOS: `~/CIO-Control/workspace`
- Windows: `$HOME/CIO-Control/workspace`

Backups are stored beside this workspace unless an explicit output
folder is supplied. Use `--workspace PATH` to select another location.

Developer editable installations retain their existing repository
workspace. Existing reviews are not moved automatically.

## Emplacement des revues apres installation standard

Les revues sont conservees dans `CIO-Control/workspace`, dans votre
dossier personnel. Les sauvegardes sont placees a cote de cet espace.

Utilisez `--workspace PATH` pour choisir un autre emplacement.
Les installations de developpement conservent leur ancien emplacement.
Aucune revue existante n'est deplacee automatiquement.

See PACKAGING-VALIDATION.md for the current validation scope.
