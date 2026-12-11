# Attempt 015 - VOY-BOUNDARY-01 v2: la fine della riga N predice l'apertura della riga N+1?
Data: 2026-12-11. Stato: PREREGISTRATION (nessuna misura eseguita). ESPLORATIVO, non qualificante secondo PROTOCOL.md v1 (nessun rivale Timm-Schinner). Holdout CHIUSO: HOLDOUT.md non aperto, nessun folio riservato.
Sostituisce la v1 (SHA-256 b81b0966d4f31b158e20a80b2f59792a947a945bacfcc52137c7b708ce4a4196), mai pubblicata. Provenienza: [U] = indicata dall'utente; [D] = scelta del redattore confermata dall'utente l'11 dic 2026.

## Domanda
Dentro il paragrafo, la classe dell'ultima parola della riga N aggiunge informazione sulla classe di apertura della riga N+1, oltre a apertura di N, posizione e lunghezza di entrambe le righe? Distinta da 008 (riuso lessicale del corpo) e da LINE_MEMORY (similarita' di intere righe).

## Dati [U]
- Solo ZL3b training-only filtrato, SHA-256 atteso dea09c32de148c2bbf592b00e3042993cc57d967c615159ccef458e82270cbe9, letto solo da $VOYNICH_DATA_DIR. STOP se diverso. Mai data/*.txt originali ne' HOLDOUT.md.
- Split storico di 005: gruppo = SHA256(str(leaf)+':20261114') mod 2, leaf = intero dopo 'f' nel nome pagina; recto, verso e pannelli dello stesso foglio numerato condividono il gruppo per costruzione. Il bifolio coniugato non e' raggruppato (limite). Test sintetico obbligatorio: f12r, f12v, f12r1, f12v2 -> stesso gruppo.
- Parser e raggruppamento (leaf,page,para) come 005 (righe con P nel locus; *P/@P apre il paragrafo; pulizia di <...>, {...}, [...]; separatori . , spazio; a-z minuscole), con la regola di posizione sotto.

## Tokenizzazione e eleggibilita' (posizioni fissate PRIMA della pulizia)
1. Il corpo grezzo della riga si divide sui separatori in token grezzi; i token grezzi vuoti si scartano. Le posizioni iniziale e finale sono quelle del primo e dell'ultimo token grezzo.
2. Un token grezzo e' NON LESSICALE se contiene '?' oppure resta vuoto dopo la pulizia di 005. I token non lessicali interni non contano come parole (come in 005) ma NON spostano le posizioni estreme.
3. Ultima parola di N: e' l'ultimo token grezzo; se e' non lessicale, N e' ineleggibile come N. La parola precedente NON diventa l'ultima per effetto del parser. Regola analoga per l'apertura: se il primo token grezzo di una riga e' non lessicale, la riga e' ineleggibile per quel ruolo (apertura di N e apertura di N+1).
4. Coppia (N, N+1) eleggibile solo se: righe numerate consecutive nello stesso paragrafo; N ha almeno 2 parole lessicali; apertura e ultima parola di N lessicali; apertura di N+1 lessicale. Le coppie ineleggibili sono escluse da ENTRAMBI i modelli e dalla permutazione.
5. N+1 puo' essere l'ULTIMA riga del paragrafo: scelta deliberata (la bozza iniziale parlava di sole coppie interne, come 008). L'indicatore 'N+1 ultima riga' e' covariata di M0 e M1; sensibilita' descrittiva senza peso sul verdetto: stesse analisi escludendo le coppie con N+1 ultima. Riportare i conteggi di righe escluse per ciascuna causa e per split.

## Classi e codifica [U]
- Otto classi di prefisso, ordine qo, ch, sh, d, o, y, s, altro (come 003-008).
- Fusione dei rari: classi di APERTURA con meno di 25 occorrenze come apertura di N+1 nello split di addestramento sono fuse in 'altro'. La fusione, decisa solo sul fit, si applica sia al bersaglio (apertura di N+1) sia alla covariata (apertura di N), nel fit e nella valutazione, in M0 e M1. 'altro' resta sempre.
- Coda: la classe dell'ultima parola di N conserva le otto classi originarie, senza fusione.

## Modelli [U]
Regressione logistica multinomiale, soli effetti principali. Si minimizza la SOMMA delle log-loss negative sulle coppie di fit piu' (lambda/2) x somma dei quadrati di tutti i coefficienti, INTERCETTE INCLUSE (correzione rispetto alla v1: garantisce probabilita' finite per classi senza esempi), lambda = 1,0 fisso, mai tarato; L-BFGS. La somma (non la media) implica che la penalita' relativa diminuisce con n.
- Eval: una classe del bersaglio assente dal fit viene mappata dalla mappa di fusione del fit (rari -> 'altro'); se 'altro' ha zero esempi nel fit resta una classe con logit penalizzato, quindi probabilita' finita e identica trattamento per M0 e M1. Nessun troncamento ad hoc delle probabilita'.
- M0 covariate: apertura di N (dopo fusione); posizione di N+1 (2, 3, 4, 5+); indicatore N+1 ultima; fascia di lunghezza (parole lessicali) di N e di N+1, terzili calcolati sul fit; gruppo Currier A/B/? dalla testata.
- M1 = M0 piu' classe dell'ultima parola di N (8 classi).
- Guadagno G = log-loss media per coppia di M0 meno quella di M1 sullo split di valutazione, in nat per coppia; positivo = M1 migliore. Due direzioni: fit0->eval1, fit1->eval0. Paragrafi con poche coppie: tutti inclusi; l'unita' di inferenza e' il foglio; riportare coppie e fogli per split.

## Nullo [U]
9.999 permutazioni, seme numpy default_rng(20261211). In ogni permutazione, dentro ogni paragrafo, si rimescolano le classi di coda fra le righe N eleggibili; aperture, lunghezze, posizioni, gruppi e insieme delle coppie restano fissi; poi si rieseguono per intero fit e valutazione in entrambe le direzioni. p unilaterale = (1 + #{G_nullo >= G_osservato}) / 10.000 per direzione.
Il nullo CONSERVA la composizione delle code per paragrafo, ROMPE l'adiacenza locale coda(N)-apertura(N+1) e ROMPE ANCHE ogni associazione fra la coda di N e la sua posizione, la sua lunghezza, la sua apertura e il suo gruppo. Questa seconda rottura puo' alterare la dimensione del test: vedi scenario NULL-B in calibrazione.

## Criteri [U]
- SOSTENUTO: in ENTRAMBE le direzioni G >= 0,003 e p <= 0,025.
- COMPATIBILE CON EFFETTO TRASCURABILE a questa scala: gli IC 95% di G in entrambe le direzioni entro +-0,003. IC per percentile da 2.000 ricampionamenti di fogli interi dello split di valutazione (seme SeedSequence([20261212, direzione])), CONDIZIONATI ai modelli gia' addestrati sul fit: non includono l'incertezza del fit.
- Altrimenti INCONCLUSIVO. Endpoint primario unico, intersezione delle due direzioni: nessuna correzione di Holm.
- Soglia 0,003 provvisoria: verificata dalla calibrazione. Un 97,5-esimo percentile nullo >= 0,003 BLOCCA il run reale; nessuna riduzione ad hoc, serve emendamento.

## Diagnostico lag 2 e sensibilita' (nessun peso sul verdetto)
Lag 2: bersaglio apertura di N+1, covariata aggiuntiva = coda di N-1 rispetto a M1, su terne consecutive tutte eleggibili, stessa procedura. Guadagno >= 0,003 con p <= 0,025 in entrambe le direzioni => 'dipendenza non limitata alla coppia adiacente: sospetta eterogeneita' non controllata'. Piu' la sensibilita' del punto 5 e i conteggi delle esclusioni.

## Calibrazione sintetica OBBLIGATORIA (prima del run reale)
Struttura SINTETICA e dichiarata, non tratta dal corpus, per non toccare testo e dimensionata sull'ordine di grandezza di 008 (circa 1.000-1.600 coppie per split): 80 fogli numerati 1..80, 2 pagine per foglio, 1-3 paragrafi per pagina (uniforme), 4-12 righe per paragrafo (uniforme), lunghezza di riga = Poisson(8) troncata a [2,16], gruppo Currier per foglio A con p=0,55 altrimenti B. Split con la stessa regola hash. Nessun '?' nei dati sintetici (il parser e' testato a parte).
Classi nell'ordine [qo,ch,sh,d,o,y,s,altro]. Probabilita' base di apertura b = [0,18; 0,14; 0,08; 0,14; 0,10; 0,12; 0,08; 0,16]; base di coda t = [0,10; 0,10; 0,08; 0,20; 0,12; 0,25; 0,05; 0,10].
- Generatore di apertura: prima riga di paragrafo ~ b; poi P(j|i) proporzionale a b_j x (0,6 se j == i, altrimenti 1).
- NULL-A: code iid ~ t; nessun effetto della coda sull'apertura.
- NULL-B: code che dipendono da posizione, lunghezza e apertura di N, senza effetto diretto sull'apertura successiva: P(coda=k) proporzionale a t_k x moltiplicatori: 'y' x2 se N lunga (terzile alto), 'd' x2 se N corta (terzile basso), 'qo' x3 se N e' la prima riga del paragrafo, x2 se la coda ha la stessa classe dell'apertura di N. L'apertura di N+1 dipende da covariate di M0 ma non dalla coda: 'o' x1,8 se N+1 e' ultima, 'sh' x1,8 se N+1 e' lunga.
- PIANTATO: come NULL-A ma con probabilita' q l'apertura di N+1 e' sostituita da (indice coda di N + 1) mod 8.
Semi: dataset con numpy SeedSequence([20261211, s, ...]): NULL-A s=1 [k]; NULL-B s=2 [k]; PILOTA s=3 [indice di q, k], k=0..19; POTENZA s=5 [k], k=0..99, disgiunto dal pilota; descrittivo s=6 [k], k=0..99. Permutazioni dentro la calibrazione: 199, default_rng(SeedSequence([20261211, 4, s, k])), cosi' p>=0,005 e 'p<=0,025' equivale a <=4 permutazioni con G_nullo >= G_osservato.
Esami, tutti riportati come CONTEGGI su 100 e come percentuali:
1. Parser: almeno 16 casi costruiti a mano, atteso esatto 16/16: glosse {..}; marcatori <..>; [a:b]; '?' in ultima parola (riga ineleggibile, la penultima NON diventa ultima); '?' in prima parola (ineleggibile come apertura di N+1 e di N); ultimo token grezzo vuoto dopo pulizia; riga di una parola; confine *P/@P; riga non consecutiva; stesso gruppo per f12r/f12v/f12r1/f12v2.
2. NULL-A e NULL-B (100 dataset ciascuno): rifiuti a p<=0,025 per direzione <= 5/100; 'SOSTENUTO' <= 1/100; 97,5-esimo percentile (np.percentile lineare) dei G nulli raggruppati nelle due direzioni (200 valori) < 0,003. Se NULL-B supera uno dei limiti, il run reale resta fermo finche' il nullo non e' rivisto per emendamento e ricalibrato.
3. Pilota (20 dataset per ciascun q in {0,01; 0,02; 0,04; 0,08; 0,16}): q* = il piu' piccolo q con G medio fuori campione >= 0,006 (media sulle due direzioni). Se NESSUN q raggiunge 0,006: esito NON INTERPRETABILE (potenza non dimostrabile alla scala richiesta), run reale bloccato, griglia non estesa senza emendamento.
4. Potenza (100 dataset nuovi, q = q*): 'SOSTENUTO' >= 80/100. Descrittivo senza soglia: stesso conteggio per il q della griglia immediatamente inferiore a q*.
5. Una calibrazione fallita rende il verdetto NON INTERPRETABILE e blocca il run reale.

## Esposizioni precedenti e limiti
- Le aperture sono state studiate sul corpus intero (001-006, LINE_MEMORY, Round 2-5): nessun risultato qui e' una scoperta indipendente. HOLDOUT non aperto, non usato per scegliere il test.
- Esposizione 'chol' (dichiarazione dell'utente; script e risultati non visti da chi redige): laboratorio web della conversazione, script robustness.cjs, risultati robustness.json, su ZL3b-n.txt (bf5b6d4a...) e IT2a-n.txt (7f27a8b0...) integrali, 206 superfici comuni con righe di paragrafo, senza le esclusioni del training ufficiale; split alternato per ordine di apparizione, recto, verso e pannelli nello stesso gruppo (diverso da 005); virgole EVA come separatori; test ipergeometrico unilaterale stratificato per superficie, righe con ultima forma illeggibile scartate; nel gruppo di verifica del laboratorio 'chol' a fine riga 2 contro 24,49 attese (ZL) e 2 contro 25,63 (IT). E' una esposizione ESPLORATIVA ai corpus integrali sulla frequenza marginale a fine riga; lo script non stimava la relazione coda di N - apertura di N+1.
- Classi per prefisso arbitrarie; ordine delle righe scambiabile nel nullo; la fine riga puo' riflettere layout/a capo (re-flow) non controllato; il test non distingue scrittura da impaginazione.
- Intervalli condizionati ai modelli addestrati. Nessun confronto Timm-Schinner: non qualificante. CI non eseguita: NON VERIFICATO fino a job verde. Nessuna inferenza su traduzione, lingua o meccanismo.
