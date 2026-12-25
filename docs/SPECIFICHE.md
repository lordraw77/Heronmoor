# Specifiche · Heronmoor 1.0

Stato al 25 dicembre 2026. Sostituisce la scheda «Specifiche di sviluppo» (scritta con il nome Locandiere).

## Ambito
- **Dentro:** web installabile (PWA), 1-4 giocatori piu' compagni, italiano e inglese, 4 difficolta',
  «La campana sommersa» completa, mappe tattiche e animazioni, narrazione con modello facoltativa,
  salvataggio automatico, self-hosting, codice pubblico AGPL-3.0.
- **Fuori:** voce, editor di avventure, altri mondi, pagamenti, immagini generate.

## Requisiti
| Id | Requisito | Si accetta quando | Stato |
|---|---|---|---|
| R01 | Nuova campagna: avventura, difficolta', lingua | La campagna fissa id e versione | Fatto (una sola avventura) |
| R02 | Creazione guidata del personaggio | Un neofita finisce senza digitare numeri | Da fare (gruppo fisso) |
| R03 | Azioni suggerite e testo libero | Il testo diventa un comando o una domanda | Solo azioni |
| R04 | Tiro del giocatore | Si risolve una volta sola, anche con doppio clic | Fatto |
| R05 | Tiri nascosti | Nessuna risposta li contiene | Fatto |
| R06 | Combattimento 5e (2024) | Iniziativa, critici, TS morte, condizioni, incantesimi delle 4 classi | Fatto |
| R07 | Difficolta' | Cambiano incontri, tattica, aiuti e scorte | Fatto |
| R08 | Esplorazione | Giorni, azioni, luoghi, indizi, fiducia, incarichi, enigmi, finali | Fatto |
| R09 | PNG | Atteggiamento, obiettivo, segreto; rivelano solo il consentito | Parziale (senza dialogo libero) |
| R10 | Party online | Turni ordinati; chi e' assente diventa compagno | Da fare |
| R11 | Azioni definitive | Ricaricare non riporta indietro nulla | Fatto |
| R12 | Lingue | Nessun testo mancante in IT e EN | Fatto |
| R13 | Telefono, tablet, PC | Stesse funzioni da 360 px in su | Fatto, da provare su dispositivi veri |
| R14-R18 | Dicerie, popolamento variabile, mostri erranti, morale, allarme | Definiti nel pacchetto avventura | Fatto |
| R19 | Controllo del gruppo | Scelto a ogni partita: tutto il gruppo o solo il proprio | Fatto |
| R20 | Griglia tattica | 1 casella = 1,5 m, movimento, ostacoli, gittate, linea di vista, aree | Fatto |
| R21 | Self-hosting | `docker compose up` con password; backup e ripristino documentati | Scritto, da provare con Docker |
| R22 | Account personali | Ogni giocatore vede solo le sue partite | Da fare (serve per R10) |

## Griglia: regole e semplificazioni
Acqua e macerie costano doppio, diagonali 1. Attacchi di opportunita', Scatto, Disimpegno, azione scaltra.
Svantaggio a distanza con un nemico accanto. Niente coperture ne' creature grandi; Sonno colpisce solo i nemici;
le armi da lancio non si esauriscono.

## Obiettivi non funzionali (da misurare)
Motore sotto 300 ms; primo testo narrato entro 3 s; 10 campagne attive insieme; chiavi solo sul server.

## Bilanciamento
100 campagne per difficolta' con un giocatore simulato, gruppo sopravvissuto: facile 100%, normale ~86%,
difficile ~73%, esperto ~44%.
