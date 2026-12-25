// Copyright 2026 Zuhal Karadavut
// SPDX-License-Identifier: Apache-2.0
/**
 * German and Turkish for the race page.
 *
 * English stays the only source. The page and its code keep writing English, and this module swaps each
 * English text it knows for its translation the moment it appears in the page. A text it does not know
 * stays English, so a new or changed sentence can never break the page; it only shows untranslated.
 * Only what is shown changes: no code reads text back from the page, so the program sees English
 * throughout (the board's "You" row, for example, is still found by its English name).
 */

export type Lang = "en" | "de" | "tr";

const LANGS: readonly Lang[] = ["en", "de", "tr"];
const LABELS: Readonly<Record<Lang, string>> = {
  en: "English",
  de: "Deutsch",
  tr: "Türkçe",
};
const isLang = (value: string | null): value is Lang => value === "en" || value === "de" || value === "tr";

const STORE_KEY = "tunnel-taught-lang";

/** The address decides first (?lang=de, ?lang=tr, ?lang=en), then the last choice made here, then the browser. */
export function pickLang(search: string, stored: string | null, browser: readonly string[]): Lang {
  const asked = new URLSearchParams(search).get("lang");
  if (isLang(asked)) return asked;
  if (isLang(stored)) return stored;
  const first = browser[0]?.toLowerCase() ?? "";
  if (first.startsWith("de")) return "de";
  if (first.startsWith("tr")) return "tr";
  return "en";
}

/** "1.103" as German writes it, "1,103". Only for numbers the patterns captured: model names such as
 * "GPT-6.2" or "LFM3-1.7B" also hold a point between digits and must keep it. */
const num = (s: string): string => s.replace(".", ",");

const EXACT: ReadonlyMap<string, string> = new Map([
  // Header and introduction.
  ["Race it", "Spielen"],
  ["Break it", "Knacken"],
  ["GitHub (Source & Star) ↗", "GitHub (Code & Stern) ↗"],
  ["Install offline app", "Offline-App installieren"],
  ["Wrap the cargo. Least drag wins.", "Verkleide die Last. Der geringste Widerstand gewinnt."],
  ["The round cargo has to go through the wind tunnel. Draw one closed outline around it and the tunnel measures the drag of what you built. Below is a typical shape of every designer that has sat the exam so far: language models and a blind random search, each with eight tunnel runs per attempt.",
    "Die runde Last muss durch den Windkanal. Zeichne eine geschlossene Hülle um sie, und der Kanal misst den Widerstand deines Entwurfs. Unten steht eine typische Form jedes Designers, der die Prüfung bisher abgelegt hat: Sprachmodelle und eine blinde Zufallssuche, jeweils mit acht Kanalläufen pro Versuch."],
  ["Draw around the cargo, or pick a preset below", "Zeichne um die Last, oder wähle unten eine Vorlage"],
  ["Draw a closed loop around the cargo, or pick a preset below, to compare its drag.",
    "Zeichne eine geschlossene Hülle um die Last, oder wähle unten eine Vorlage, um den Widerstand zu vergleichen."],
  ["Draw around the cargo, or tap Mirror to draw one side", "Zeichne um die Last, oder tippe auf Spiegeln für eine Seite"],
  ["Draw one loop around the round cargo and race 37 AI designers in your browser.",
    "Zeichne eine Schleife um die runde Last und tritt im Browser gegen 37 KI-Designer an."],
  ["Primary controls", "Hauptwerkzeuge"],
  ["More", "Mehr"],
  ["Less", "Weniger"],
  ["Quick try", "Schnellstart"],
  ["More tools: presets, Outline editor, files & LLM prompt", "Mehr Werkzeuge: Vorlagen, Hülleneditor, Dateien und LLM-Prompt"],
  ["More presets", "Weitere Vorlagen"],
  ["Precision", "Präzision"],
  ["Name", "Name"],
  ["Your name or @handle", "Dein Name oder @Handle"],
  ["Download PNG", "PNG laden"],
  ["Post to X", "Auf X posten"],
  ["Copy link", "Link kopieren"],
  ["Save to public board", "In Bestenliste speichern"],
  ["Saved on this device instantly. Public board opens a pre-filled GitHub entry.", "Sofort auf diesem Gerät gespeichert. Die öffentliche Liste öffnet einen vorausgefüllten GitHub-Eintrag."],
  ["Mirror on: draw the top or bottom half from nose to tail", "Spiegeln an: zeichne nur die obere oder untere Hälfte von vorn nach hinten"],
  ["Drag any point directly, or tap Focus to zoom closer", "Ziehe Punkte direkt, oder tippe auf Fokus zum Heranzoomen"],
  ["Drag to pan around the zoomed tunnel", "Ziehe, um den gezoomten Kanal zu verschieben"],
  ["Tap Focus or + to zoom in before panning", "Tippe auf Fokus oder +, um vor dem Verschieben hineinzuzoomen"],
  ["Trace a longer curve from nose to tail along one side", "Zeichne eine längere Kurve von vorn nach hinten auf einer Seite"],
  ["Draw a fuller curve around the cargo (or tap Mirror to draw one side)", "Zeichne eine größere Kurve um die Last (oder tippe auf Spiegeln)"],
  ["Mirror preview: release when the green outline wraps the cargo", "Spiegelvorschau: lass los, sobald die grüne Hülle die Last umschließt"],
  ["Drawing and zoom controls", "Zeichen- und Zoomsteuerung"],
  ["Tool mode", "Werkzeug"],
  ["Zoom controls", "Zoom"],
  ["Quick edits", "Schnellbearbeitung"],
  ["Draw", "Zeichnen"],
  ["Draw a closed outline around the cargo", "Eine geschlossene Hülle um die Last zeichnen"],
  ["Mirror", "Spiegeln"],
  ["Draw one side and mirror it smoothly across the wind axis", "Eine Seite zeichnen und an der Windachse spiegeln"],
  ["Move pts", "Punkte"],
  ["Drag individual points directly on the wind tunnel", "Einzelne Punkte direkt im Windkanal ziehen"],
  ["Pan", "Verschieben"],
  ["Drag to pan around when zoomed in", "Bei Zoom den Ausschnitt verschieben"],
  ["Focus", "Fokus"],
  ["Zoom straight into the cargo and build box", "Direkt auf Last und Baufeld zoomen"],
  ["Reset zoom to the full tunnel", "Zoom auf den ganzen Kanal zurücksetzen"],
  ["Undo last change", "Letzte Änderung rückgängig machen"],
  ["Redo change", "Änderung wiederholen"],
  ["Smooth the outline without cutting the cargo", "Hülle glätten, ohne die Last zu schneiden"],
  ["Blunt wall", "Stumpfe Wand"],
  ["Tall flat wall around the cargo: watch high drag and shedding", "Hohe flache Wand um die Last: starker Widerstand und Ablösung"],
  ["Reverse drop", "Umgekehrter Tropfen"],
  ["Sharp nose upwind, blunt back downwind", "Spitze gegen den Wind, stumpfes Ende hinten"],
  ["Surprise me", "Zufallsform"],
  ["Generate a random valid fairing to test or improve", "Zufällige gültige Hülle zum Testen und Verbessern erzeugen"],
  ["drew a mirrored outline", "gespiegelte Hülle gezeichnet"],
  ["loaded blunt wall", "stumpfe Wand geladen"],
  ["loaded reverse drop", "umgekehrten Tropfen geladen"],
  ["rolled random fairing", "Zufallsform erzeugt"],
  ["smoothed outline", "Hülle geglättet"],
  ["Ways to play and test models", "Möglichkeiten zum Spielen und Modelltesten"],
  ["1 · Sculpt & zoom", "1 · Formen und zoomen"],
  ["Tap", "Tippe auf"],
  ["or pinch to zoom into the cargo. Try", "oder zoome mit zwei Fingern auf die Last. Nutze"],
  [" to trace just one side, then refine inside ", ", um nur eine Seite zu zeichnen, und verfeinere die Form dann im "],
  ["with", "mit"],
  ["hints.", "als Hinweis."],
  ["Zoom to cargo", "Auf Last zoomen"],
  ["2 · Pit your own LLM", "2 · Eigenes LLM testen"],
  ["Copy the wind-tunnel prompt into ChatGPT, Claude, Gemini, or any local model. Paste its JSON outline into",
    "Kopiere den Windkanal-Prompt in ChatGPT, Claude, Gemini oder ein beliebiges lokales Modell. Füge seine JSON-Hülle unter"],
  ["Outline editor → Paste", "Hülleneditor → Einfügen"],
  ["and watch it race live.", "ein und sieh zu, wie es live antritt."],
  ["Copy LLM prompt", "LLM-Prompt kopieren"],
  ["Enter open board ↗", "Offene Rangliste ↗"],
  ["Copied prompt. Paste the model's JSON into Outline editor -> Paste.", "Prompt kopiert. Füge das JSON des Modells unter Hülleneditor -> Einfügen ein."],
  ["3 · Watch LFM3-1.7B", "3 · LFM3-1.7B ansehen"],
  ["Ask LFM3-1.7B ↗", "LFM3-1.7B fragen ↗"],
  ["First score recorded.", "Erster Wert gespeichert."],
  ["New personal best.", "Neue persönliche Bestleistung."],
  ["Wind tunnel. Draw a closed outline inside the dashed box, or move the points of the outline: Tab picks a point, the arrow keys move it.",
    "Windkanal. Zeichne eine geschlossene Hülle in das gestrichelte Feld, oder verschiebe ihre Punkte: Tab wählt einen Punkt, die Pfeiltasten bewegen ihn."],

  // Flow view.
  ["Show", "Anzeigen"],
  ["Swirl", "Wirbel"],
  ["Speed", "Geschwindigkeit"],
  ["Pressure", "Druck"],
  ["Point at the tunnel, or tap it, to read the flow there.", "Zeige auf den Kanal oder tippe ihn an, um die Strömung dort abzulesen."],
  ["Swirl: warm turns counter-clockwise, cold clockwise.", "Wirbel: warm dreht gegen den Uhrzeigersinn, kalt im Uhrzeigersinn."],
  ["Speed: the darker, the faster.", "Geschwindigkeit: je dunkler, desto schneller."],
  ["Pressure, averaged over a vortex's passing: warm above the air beside the tunnel's edge, cold below.",
    "Druck, gemittelt über den Durchgang eines Wirbels: warm über der Luft am Rand des Kanals, kalt darunter."],
  ["bare cargo", "nackte Last"],
  ["drew a new outline", "neue Hülle gezeichnet"],
  ["edited outline", "Hülle bearbeitet"],
  ["opened a shared shape", "geteilte Form geöffnet"],
  ["Shared shape", "Geteilte Form"],
  ["showed your shape", "deine Form gezeigt"],
  ["Precision cargo fairing canvas. Drag points, click an edge to insert a point, Tab picks points, arrow keys nudge, Delete removes.",
    "Präzisionsfläche für die Verkleidung. Ziehe Punkte, klicke auf eine Kante für einen neuen Punkt, Tab wählt Punkte, Pfeiltasten verschieben, Entf löscht."],
  ["Paste JSON [[x, y], ...], exported design JSON, CSV x,y rows, or a #shape=... link",
    "JSON [[x, y], ...], exportiertes Entwurfs-JSON, CSV-Zeilen x,y oder einen #shape=...-Link einfügen"],

  // Readout and controls.
  ["Live drag readout and quick controls", "Widerstand live und Bedienung"],
  ["Bare cargo", "Nackte Last"],
  ["Your shape", "Deine Form"],
  ["You", "Du"],
  ["starting the tunnel", "der Kanal startet"],
  ["measuring", "misst"],
  ["let go of the point to measure this shape", "lass den Punkt los, um diese Form zu messen"],
  ["The flow became unstable for this shape. That happens to tall ones; try a lower one.",
    "Die Strömung wurde bei dieser Form instabil. Das passiert bei hohen Formen; versuch eine flachere."],
  ["letting the flow settle, the number is rough", "die Strömung beruhigt sich, die Zahl ist noch grob"],
  ["same as the bare cargo", "gleich wie die nackte Last"],
  ["The graphics device was reset. Reload the page.", "Die Grafikkarte wurde zurückgesetzt. Lade die Seite neu."],
  ["Start from", "Starte mit"],
  ["Teardrop", "Tropfen"],
  ["Ellipse", "Ellipse"],
  ["Wedge", "Keil"],
  ["Airfoil", "Profil"],
  ["Tunnel", "Kanal"],
  ["Outline editor", "Hülleneditor"],
  ["Reset", "Zurücksetzen"],
  ["Reset tunnel to bare cargo", "Kanal auf die nackte Last zurücksetzen"],
  ["Run again", "Noch einmal messen"],
  ["Design", "Entwurf"],
  ["Import", "Importieren"],
  ["Export", "Exportieren"],
  ["Import a JSON, CSV, or .dat design file", "Eine Entwurfsdatei als JSON, CSV oder .dat importieren"],
  ["Download this design as JSON", "Diesen Entwurf als JSON herunterladen"],
  ["Copy outline", "Hülle kopieren"],
  ["Copied", "Kopiert"],
  ["Copy failed", "Kopieren fehlgeschlagen"],
  ["Copy failed.", "Kopieren fehlgeschlagen."],

  // Design panel.
  ["Design: move points, airfoil sliders & history", "Entwurf: Punkte verschieben, Profilregler und Verlauf"],
  ["The picked point", "Der gewählte Punkt"],
  ["No point picked", "Kein Punkt gewählt"],
  ["No point picked. Press on a point, or Tab to one.", "Kein Punkt gewählt. Drücke auf einen Punkt oder springe mit Tab hin."],
  ["No point picked. Click a point, or press Tab.", "Kein Punkt gewählt. Klicke einen Punkt an oder drücke Tab."],
  ["Mirror about the wind axis", "An der Windachse spiegeln"],
  ["Mirror about wind axis", "An der Windachse spiegeln"],
  ["This outline is not symmetric about the wind axis.", "Diese Hülle ist nicht symmetrisch zur Windachse."],
  ["Where to push", "Wo drücken?"],
  ["Drag settling and airfoil sliders", "Einschwingen des Widerstands und Profilregler"],
  ["Drag of this shape", "Widerstand dieser Form"],
  ["School's guess", "Schätzung der Schule"],
  ["The drag over the run as the flow settles. The shaded part is averaged into the number.",
    "Der Widerstand während des Laufs, bis sich die Strömung beruhigt. Der schattierte Teil wird zur Zahl gemittelt."],
  ["Airfoil shape", "Profilform"],
  ["Thickness", "Dicke"],
  ["Camber", "Wölbung"],
  ["Camber at", "Wölbung bei"],
  ["History of moves", "Verlauf der Schritte"],
  ["History", "Verlauf"],
  ["Undo", "Rückgängig"],
  ["Redo", "Wiederholen"],
  ["That is not a place in the tunnel.", "Diese Stelle liegt nicht im Kanal."],
  ["Held at the edge of the build box.", "Am Rand des Baufelds gehalten."],
  ["Held at the build box.", "Am Baufeld gehalten."],
  ["Move cancelled.", "Verschieben abgebrochen."],
  ["Let go of the point first.", "Lass den Punkt zuerst los."],
  ["That is not a number.", "Das ist keine Zahl."],
  ["The school's guesser did not load.", "Der Schätzer der Schule wurde nicht geladen."],
  ["The drag guesser did not load.", "Der Widerstandsschätzer wurde nicht geladen."],

  // Challenge and board.
  ["Can you beat the AI?", "Schlägst du die KI?"],
  ["Share score & card", "Ergebnis und Karte teilen"],
  ["Get the official score", "Offiziellen Wert holen"],
  ["Asking the desk", "Frage den Schalter"],
  ["Ask again", "Erneut fragen"],
  ["Official score in", "Offizieller Wert da"],
  ["Submit to leaderboard", "In die Bestenliste eintragen"],
  ["Asking the official desk on Hugging Face. A desk that has slept takes about a minute to wake.",
    "Frage den offiziellen Schalter auf Hugging Face. Ein Schalter, der geschlafen hat, braucht etwa eine Minute zum Aufwachen."],
  ["The desk's answer came while another shape was on show, so it was set aside. Show your shape again with its row on the board to ask once more.",
    "Die Antwort des Schalters kam, während eine andere Form gezeigt wurde, deshalb wurde sie beiseitegelegt. Zeige deine Form über ihre Zeile in der Tabelle erneut, um noch einmal zu fragen."],
  ["the official desk", "dem offiziellen Schalter"],
  [" yourself; signed in to Hugging Face you get more card time there.", " ein; angemeldet bei Hugging Face bekommst du dort mehr Rechenzeit."],
  ["Leaderboard", "Bestenliste"],
  ["Filter leaderboard", "Bestenliste filtern"],
  ["Designer", "Designer"],
  ["Here", "Hier"],
  ["Official", "Offiziell"],
  ["Best of n", "Bester von n"],
  ["vs cargo", "ggü. Last"],
  ["show", "zeigen"],
  ["showing", "gezeigt"],
  ["locked", "gesperrt"],
  ["No designer shapes unlocked yet. Measure a fairing of your own to start unlocking them.",
    "Noch keine Designer-Formen freigeschaltet. Miss eine eigene Verkleidung, um sie freizuschalten."],
  ["All designer shapes are unlocked.", "Alle Designer-Formen sind freigeschaltet."],

  // Notes under the board.
  ["This page is the practice judge. For the official score of a shape, copy its outline and paste it at the",
    "Diese Seite ist der Übungsrichter. Für den offiziellen Wert einer Form kopiere ihre Hülle und füge sie am"],
  ["official desk", "offiziellen Schalter"],
  [": the same judge as the board, on a graphics card at Hugging Face, in a few seconds.",
    " ein: derselbe Richter wie in der Tabelle, auf einer Grafikkarte bei Hugging Face, in wenigen Sekunden."],
  ["The project also taught a small open model, LFM3-1.7B, to design with the tunnel as its only teacher.",
    "Das Projekt hat auch einem kleinen offenen Modell, LFM3-1.7B, das Entwerfen beigebracht, mit dem Kanal als einzigem Lehrer."],
  ["Ask it for an outline", "Bitte es um eine Hülle"],
  [": pick a task, read the paper it reads, and see its shape and drag next to the bare cargo.",
    ": Wähle eine Aufgabe, lies das Blatt, das es liest, und sieh seine Form und ihren Widerstand neben der nackten Last."],
  ["Have a model of your own?", "Hast du ein eigenes Modell?"],
  ["Put it on the board", "Bring es auf die Rangliste"],
  [": it sits the same exam through your own chat endpoint and key, every attempt is checked again from its replies, and it gets a row with your name.",
    ": Es legt dieselbe Prüfung über deinen eigenen Chat-Endpunkt und Schlüssel ab, jeder Versuch wird aus seinen Antworten noch einmal geprüft, und es bekommt eine Zeile mit deinem Namen."],
  ["Every answer, the code and the method:", "Jede Antwort, der Code und die Methode:"],
  ["· Built by", "· Gebaut von"],
  ["For teams & hiring", "Für Teams & Recruiting"],
  ["First sitting of the exam, 5 and 6 December 2026. An attempt is 8 tunnel runs, and its best run is scored officially. The sitting found five weak spots in the judge itself; they are closed, and both drags of a row are what the judge of today measures for the outline of that sitting. An outline that the rules of today refuse has no score. Each row is the middle one of a designer's scored attempts: as many of them were better as were worse, and with an even number it is the worse of the two in the middle. \"Best of n\" is its best official drag and the number of its attempts, those without a score included. Blind search draws every shape by chance. Reynolds number 100. \"Here\" is the quick tunnel of this page: 12 cells per cargo diameter and one position of the body on the grid. \"Official\" is the referee: 24 cells per diameter, curved walls, the mean of 4 positions on the grid, and after the ± sign half the spread between them. This is one task with five attempts or fewer per hosted model and ten for each row taught here, so it is not a ranking of models.",
    "Erste Prüfung, 5. und 6. Dezember 2026. Ein Versuch sind 8 Kanalläufe, und sein bester Lauf wird offiziell gewertet. Die Prüfung hat fünf Schwachstellen im Richter selbst gefunden; sie sind behoben, und beide Widerstände einer Zeile sind das, was der heutige Richter für die Hülle aus dieser Prüfung misst. Eine Hülle, die die heutigen Regeln ablehnen, hat keinen Wert. Jede Zeile ist der mittlere der gewerteten Versuche eines Designers: Gleich viele waren besser wie schlechter, und bei einer geraden Anzahl ist es der schlechtere der beiden mittleren. „Bester von n“ ist sein bester offizieller Widerstand und die Zahl seiner Versuche, auch der ohne Wert. Die blinde Suche zieht jede Form zufällig. Reynolds-Zahl 100. „Hier“ ist der schnelle Kanal dieser Seite: 12 Zellen pro Lastdurchmesser und eine Lage des Körpers im Gitter. „Offiziell“ ist der Schiedsrichter: 24 Zellen pro Durchmesser, gekrümmte Wände, der Mittelwert aus 4 Lagen im Gitter und nach dem ±-Zeichen die halbe Streuung zwischen ihnen. Das ist eine Aufgabe mit höchstens fünf Versuchen pro gehostetem Modell und zehn für jede hier trainierte Zeile, also keine Rangliste der Modelle."],
  [" The flow is computed on your graphics card (WebGPU).", " Die Strömung wird auf deiner Grafikkarte berechnet (WebGPU)."],
  [" Your browser has no WebGPU, so the flow is computed on the processor and takes about a minute per shape.",
    " Dein Browser hat kein WebGPU, daher wird die Strömung auf dem Prozessor berechnet und braucht etwa eine Minute pro Form."],

  ["This tunnel taught a small model to draw. It leads the exam board at 1.103, but it had seen the exam's cargo in training. Taught without that cargo it reaches 1.118. Ask the first one for a fairing live on Hugging Face.",
    "Dieser Kanal hat einem kleinen Modell das Zeichnen beigebracht. Es führt die Rangliste der Prüfung mit 1,103 an, hatte die Last der Prüfung aber schon im Training gesehen. Ohne diese Last gelernt erreicht es 1,118. Frag das erste live auf Hugging Face nach einer Verkleidung."],
  // Outline editor.
  ["Drag any point, click an edge to add one, scroll to zoom, or drop a design file.",
    "Ziehe einen Punkt, klicke auf eine Kante für einen neuen, scrolle zum Zoomen oder lege eine Entwurfsdatei ab."],
  ["School's drag guess", "Widerstandsschätzung der Schule"],
  ["Close outline editor", "Hülleneditor schließen"],
  ["Zoom out", "Verkleinern"],
  ["Zoom in", "Vergrößern"],
  ["Fit", "Einpassen"],
  ["Add point", "Punkt hinzufügen"],
  ["Delete point", "Punkt löschen"],
  ["Smooth", "Glätten"],
  ["Guides & precision", "Hilfen und Präzision"],
  ["Snap to grid & clearance ring", "Am Gitter und am Abstandsring einrasten"],
  ["Where to push (guesser hint)", "Wo drücken? (Hinweis des Schätzers)"],
  ["Arrows nudge 0.01 (Shift 0.1, Alt 0.001). Delete removes picked point.",
    "Pfeile verschieben um 0,01 (Umschalt 0,1, Alt 0,001). Entf löscht den gewählten Punkt."],
  ["Load outline", "Hülle laden"],
  ["Close", "Schließen"],
  ["Bare ring", "Nackter Ring"],
  ["Paste", "Einfügen"],
  ["Export JSON", "JSON exportieren"],
  ["Export CSV", "CSV exportieren"],
  ["Copy JSON", "JSON kopieren"],
  ["Cancel", "Abbrechen"],
  ["Test in wind tunnel", "Im Windkanal testen"],
  ["Guesser unavailable; test directly in the wind tunnel.", "Schätzer nicht verfügbar; teste direkt im Windkanal."],
  ["Checking where to push...", "Prüfe, wo du drücken solltest ..."],
  ["Added point. Drag to refine.", "Punkt hinzugefügt. Ziehe ihn zum Feinjustieren."],
  ["Already smooth within the cargo and box rules.", "Schon glatt im Rahmen der Last- und Feldregeln."],
  ["Smoothed outline.", "Hülle geglättet."],
  ["Reset to the shape you opened with.", "Auf die Ausgangsform zurückgesetzt."],
  ["Reset to a 16-point ring around the bare cargo.", "Auf einen Ring aus 16 Punkten um die nackte Last zurückgesetzt."],
  ["Copied raw JSON coordinates to clipboard.", "JSON-Koordinaten in die Zwischenablage kopiert."],
  ["Could not copy to clipboard.", "Kopieren in die Zwischenablage fehlgeschlagen."],

  // Share dialog.
  ["Share your score", "Teile dein Ergebnis"],
  ["Post your rank, drag score, and the AI designers you beat on any social network or app.",
    "Poste deinen Rang, deinen Widerstand und die KI-Designer, die du geschlagen hast, in jedem Netzwerk oder jeder App."],
  ["Close share dialog", "Teilen schließen"],
  ["Preview of your shareable score card", "Vorschau deiner Ergebniskarte"],
  ["Name or @handle on card & board", "Name oder @Handle auf Karte und Bestenliste"],
  ["You (or @handle)", "Du (oder @Handle)"],
  ["Share via app...", "Über App teilen ..."],
  ["Download PNG card", "Karte als PNG laden"],
  ["Copy PNG card", "Karte als PNG kopieren"],
  ["Copy image", "Bild kopieren"],
  ["Copy post", "Text kopieren"],
  ["Copy playable link", "Spiel-Link kopieren"],
  ["Post text (editable)", "Text zum Posten (änderbar)"],
  ["Share directly to", "Direkt teilen auf"],
  ["Email", "E-Mail"],
  ["Beat the AI and want your name on the public leaderboard?", "Die KI geschlagen und deinen Namen in der öffentlichen Bestenliste?"],
  ["Submit to public leaderboard ↗", "In die öffentliche Bestenliste ↗"],
  ["Could not render PNG image.", "PNG-Bild konnte nicht erstellt werden."],
  ["Downloaded 1200×630 PNG score card.", "Ergebniskarte als PNG (1200×630) geladen."],
  ["Image clipboard copy is not supported in this browser. Use Download PNG instead.",
    "Dieser Browser kann keine Bilder in die Zwischenablage kopieren. Lade stattdessen das PNG."],
  ["Copied score card image to clipboard. Paste it into any app.", "Ergebniskarte kopiert. Füge sie in jede App ein."],
  ["Could not copy image to clipboard. Use Download PNG instead.", "Bild konnte nicht kopiert werden. Lade stattdessen das PNG."],
  ["Copied post text to clipboard.", "Text kopiert."],
  ["Copied direct playable shape link.", "Spiel-Link zu deiner Form kopiert."],
  ["Shared.", "Geteilt."],
]);

type Rule = readonly [RegExp, (...groups: string[]) => string];

/** "place 7 of 31, just behind Claude Opus (1.130)" and "place 1 of 31, ahead of every designer". */
const place = (p: string, of: string, rest: string): string => {
  const behind = /^, just behind (.+) \((\d+\.\d+)\)$/.exec(rest);
  if (behind) return `Platz ${p} von ${of}, knapp hinter ${behind[1]} (${num(behind[2]!)})`;
  return `Platz ${p} von ${of}, vor allen Designern`;
};
const PLACE = String.raw`place (\d+) of (\d+)(, just behind .+? \(\d+\.\d+\)|, ahead of every designer)`;

const PATTERNS: readonly Rule[] = [
  // Numbers alone (the readout and the table): German decimal comma.
  [/^([~±+\-−]?\d+\.\d+)( ?%)?$/, (n, pct) => num(n!) + (pct ?? "")],
  [/^(\d+\.\d+) % (less|more) drag than the bare cargo(\.?)$/,
    (n, way, dot) => `${num(n!)} % ${way === "less" ? "weniger" : "mehr"} Widerstand als die nackte Last${dot}`],
  [/^measuring, (?:(\d+\.\d+) % (less|more) drag than the bare cargo|same as the bare cargo) so far$/,
    (n, way) => n
      ? `misst, bisher ${num(n)} % ${way === "less" ? "weniger" : "mehr"} Widerstand als die nackte Last`
      : "misst, bisher gleich wie die nackte Last"],
  [/^same as the bare cargo\.$/, () => "gleich wie die nackte Last."],
  [/^The school's guess before the run: (\d+\.\d+)$/, n => `Schätzung der Schule vor dem Lauf: ${num(n!)}`],
  [/^The school's guess before the run was (\d+\.\d+), (\d+\.\d+) % (low|high)\.$/,
    (g, off, way) => `Die Schätzung der Schule vor dem Lauf war ${num(g!)}, ${num(off!)} % zu ${way === "low" ? "niedrig" : "hoch"}.`],
  [/^Pressure (\d+\.\d+) \((\d+) %\) · Friction (\d+\.\d+) \((\d+) %\) · (?:Shedding ±(\d+\.\d+)|Steady wake)$/,
    (p, ps, f, fs, swing) => `Druck ${num(p!)} (${ps} %) · Reibung ${num(f!)} (${fs} %) · `
      + (swing ? `Wirbelablösung ±${num(swing)}` : "ruhiger Nachlauf")],
  [/^Draw a body around the cargo\. The AI to beat is the row “(.+)”, with a median official drag of (\d+\.\d+) over (\d+) attempts\. Below that lies the long search: (\d+\.\d+) after ([\d,]+) tunnel runs of an optimiser\. The bare cargo is (\d+\.\d+)\.$/,
    (who, med, n, search, runs, bare) => `Zeichne einen Körper um die Last. Die KI, die du schlagen musst, ist die Zeile „${who}“ `
      + `mit einem mittleren offiziellen Widerstand von ${num(med!)} über ${n} Versuche. Darunter liegt die lange Suche: `
      + `${num(search!)} nach ${runs!.replace(/,/g, ".")} Kanalläufen eines Optimierers. Die nackte Last hat ${num(bare!)}.`],
  [/^Unlocked (\d+) shapes? \(down to (.+?)\)\. (\d+) of (\d+) unlocked\.(?: Next to unlock: (.+) \((\d+\.\d+)\)\.| All designer shapes are now unlocked\.)$/,
    (n, down, u, total, next, drag) => `${n} ${n === "1" ? "Form" : "Formen"} freigeschaltet (bis hinunter zu ${down}). `
      + `${u} von ${total} freigeschaltet. `
      + (next ? `Als Nächstes: ${next} (${num(drag!)}).` : "Jetzt sind alle Designer-Formen freigeschaltet.")],
  [/^0 of (\d+) designer shapes unlocked\. Measure a shape of your own to start unlocking the leaderboard\.$/,
    total => `0 von ${total} Designer-Formen freigeschaltet. Miss eine eigene Form, um die Bestenliste freizuschalten.`],
  [/^(\d+) of (\d+) designer shapes unlocked \(your best: (\d+\.\d+)\)\. Beat (\d+\.\d+) to unlock (.+)\.$/,
    (u, total, best, drag, name) => `${u} von ${total} Designer-Formen freigeschaltet (dein Bestwert: ${num(best!)}). `
      + `Unterbiete ${num(drag!)}, um ${name} freizuschalten.`],
  [/^All (\d+) designer shapes unlocked(?: \(your best: (\d+\.\d+)\)\.)?$/,
    (total, best) => `Alle ${total} Designer-Formen freigeschaltet` + (best ? ` (dein Bestwert: ${num(best)}).` : "")],
  [/^Rank #(\d+) of (\d+)\. Keep sculpting to beat your first AI designer\.$/,
    (p, of) => `Rang ${p} von ${of}. Feile weiter, bis du deinen ersten KI-Designer schlägst.`],
  [/^Rank #(\d+) of (\d+) · Beat (\d+) of (\d+) AI designers(?: \(including (.+)\))?\.$/,
    (p, of, n, total, names) => `Rang ${p} von ${of} · ${n} von ${total} KI-Designern geschlagen`
      + (names ? ` (darunter ${names})` : "") + "."],
  [new RegExp(String.raw`^Practice judge, the tunnel of this page: (\d+\.\d+)\. Among the designers' typical shapes in the same tunnel, ${PLACE}\. The long search's winner reads (\d+\.\d+) here\.$`),
    (d, p, of, rest, search) => `Übungsrichter, der Kanal dieser Seite: ${num(d!)}. Unter den typischen Formen der Designer `
      + `im selben Kanal: ${place(p!, of!, rest!)}. Der Sieger der langen Suche hat hier ${num(search!)}.`],
  [new RegExp(String.raw`^Official judge, the desk on Hugging Face: (\d+\.\d+) ±(\d+\.\d+)\. Among the designers' median official drags on the exam board, ${PLACE}\.(.*) One shape of yours against the middle attempt of each designer\.$`),
    (d, s, p, of, rest, verdict) => `Offizieller Richter, der Schalter auf Hugging Face: ${num(d!)} ±${num(s!)}. `
      + `Unter den mittleren offiziellen Widerständen der Designer in der Prüfungstabelle: ${place(p!, of!, rest!)}.`
      + (verdict === " That is below every AI designer's median and below the long search."
        ? " Das liegt unter dem Median jedes KI-Designers und unter der langen Suche."
        : verdict === " That is below every AI designer's median." ? " Das liegt unter dem Median jedes KI-Designers." : "")
      + " Eine Form von dir gegen den mittleren Versuch jedes Designers."],
  [/^The desk answered with judge (.+) and the board was scored by judge (.+), so the two are not compared\.$/,
    (a, b) => `Der Schalter hat mit Richter ${a} geantwortet, die Tabelle wurde mit Richter ${b} gewertet, daher werden die beiden nicht verglichen.`],
  [/^No official score: Hugging Face has no free card time left today for calls from this page at your address\. Copy the outline and paste it at$/,
    () => "Kein offizieller Wert: Hugging Face hat heute keine freie Rechenzeit mehr für Aufrufe von dieser Seite unter deiner Adresse. Kopiere die Hülle und füge sie selbst bei"],
  [/^Imported (.*)\((\d+) points\)\.$/, (what, n) => `${what}importiert (${n} Punkte).`],
  [/^Exported (.+)\.$/, file => `${file} exportiert.`],
  [/^Point (\d+) of (\d+)(.*)$/, (p, of, rest) => `Punkt ${p} von ${of}${rest}`],
  [/^(\d+) \/ (\d+) points$/, (a, b) => `${a} / ${b} Punkte`],
  [/^x (-?\d+\.\d+), y (-?\d+\.\d+): (.+)$/, (x, y, rest) => {
    const where = `x ${num(x!)}, y ${num(y!)}: `;
    if (rest === "inside the body.") return where + "im Körper.";
    const speed = /^speed (-?\d+\.\d+) times the wind\.$/.exec(rest!);
    if (speed) return where + `Geschwindigkeit ${num(speed[1]!)}-mal der Wind.`;
    const pressure = /^pressure coefficient (-?\d+\.\d+), (above|below) the air at the tunnel's edge\.$/.exec(rest!);
    if (pressure) {
      return where + `Druckbeiwert ${num(pressure[1]!)}, ${pressure[2] === "above" ? "über" : "unter"} der Luft am Rand des Kanals.`;
    }
    const swirl = /^swirl (-?\d+\.\d+) wind speeds per diameter(, counter-clockwise|, clockwise)?\.$/.exec(rest!);
    if (swirl) {
      const way = swirl[2] === ", counter-clockwise" ? ", gegen den Uhrzeigersinn" : swirl[2] === ", clockwise" ? ", im Uhrzeigersinn" : "";
      return where + `Wirbel ${num(swirl[1]!)} Windgeschwindigkeiten pro Durchmesser${way}.`;
    }
    return `x ${x}, y ${y}: ${rest}`;
  }],
  [/^Arrow keys move the picked point by (\d+\.\d+), with Shift by (\d+\.\d+), with Alt by (\d+\.\d+) cargo diameters\. Tab picks the next point\. Hold Ctrl \(⌘ on a Mac\) while dragging to snap to a grid and to a circle just outside the cargo\.$/,
    (plain, coarse, fine) => `Die Pfeiltasten verschieben den gewählten Punkt um ${num(plain!)}, mit Umschalt um ${num(coarse!)}, `
      + `mit Alt um ${num(fine!)} Lastdurchmesser. Tab wählt den nächsten Punkt. Halte beim Ziehen Strg (⌘ auf dem Mac), `
      + "um an einem Gitter und an einem Kreis knapp außerhalb der Last einzurasten."],
  [/^(\d+) of (\d+) shapes unlocked · next: (.+) \((\d+\.\d+)\)$/,
    (u, total, name, drag) => `${u} von ${total} Formen freigeschaltet · als Nächstes: ${name} (${num(drag!)})`],
  [/^(\d+\.\d+) of (\d+)$/, (d, n) => `${num(d!)} von ${n}`],
  [/^started from (an? (ellipse|teardrop|wedge)|NACA \d+)$/,
    (start, kind) => "begonnen mit " + (kind === "ellipse" ? "einer Ellipse" : kind === "teardrop" ? "einem Tropfen"
      : kind === "wedge" ? "einem Keil" : start)],
  [/^(\d+\.\d+) ±(\d+\.\d+)$/, (d, s) => `${num(d!)} ±${num(s!)}`],
  [/^All \((\d+)\)$/, n => `Alle (${n})`],
  [/^Unlocked \((\d+)\)$/, n => `Freigeschaltet (${n})`],
  [/^Locked \((\d+)\)$/, n => `Gesperrt (${n})`],
  [/^Show top (\d+)$/, n => `Nur die besten ${n}`],
  [/^Show all (\d+) rows \((\d+) more\)$/, (n, more) => `Alle ${n} Zeilen zeigen (${more} weitere)`],
  [/^Beat (\d+\.\d+) in this tunnel to unlock this shape$/, d => `Unterbiete ${num(d!)} in diesem Kanal, um diese Form freizuschalten`],
  [/^Locked: beat (\d+\.\d+) to unlock (.+)$/, (d, name) => `Gesperrt: Unterbiete ${num(d!)}, um ${name} freizuschalten`],
  [/^(\d+\.\d+) below (.+) \((\d+\.\d+) % less drag than bare cargo\)\.$/,
    (d, name, pct) => `${num(d!)} unter ${name} (${num(pct!)} % weniger Widerstand als die nackte Last).`],
  [/^(\d+\.\d+) above (.+) \((\d+\.\d+) % (less|more) than bare cargo\)\.$/,
    (d, name, pct, way) => `${num(d!)} über ${name} (${num(pct!)} % ${way === "less" ? "weniger" : "mehr"} als die nackte Last).`],
  [/^Measure one fairing to unlock models \(first: (.+), (\d+\.\d+)\)$/,
    (name, d) => `Miss eine Verkleidung, um Modelle freizuschalten (erstes: ${name}, ${num(d!)})`],
  [/^Next to beat: (.+) \((\d+\.\d+)\)$/, (name, d) => `Als Nächstes schlagen: ${name} (${num(d!)})`],
  [/^Next to beat: (.+) \((\d+\.\d+)\) · (\d+\.\d+) to go$/, (name, d, gap) => `Als Nächstes schlagen: ${name} (${num(d!)}) · noch ${num(gap!)}`],
  [/^(\d+) of (\d+) designer shapes beaten$/, (u, total) => `${u} von ${total} Designer-Formen geschlagen`],
  [/^(\d+\.\d+) (better|slower) than last run\.$/, (d, way) => `${num(d!)} ${way === "better" ? "besser" : "langsamer"} als beim letzten Lauf.`],
  [/^Attempt #(\d+) · Personal best (\d+\.\d+)(?: · (.+))?$/,
    (n, best, rest) => `Versuch #${n} · Bestwert ${num(best!)}` + (rest ? ` · ${translate(rest, GERMAN) ?? rest}` : "")],
  [/^Attempt #(\d+)$/, n => `Versuch #${n}`],
  [/^Personal best (\d+\.\d+)$/, best => `Bestwert ${num(best!)}`],
];

export interface Table {
  readonly title?: string;
  readonly exact: ReadonlyMap<string, string>;
  readonly patterns: readonly Rule[];
}

export const GERMAN: Table = {
  title: "Tunnel-Taught: Verkleide die Last. Der geringste Widerstand gewinnt. | Zuhal Karadavut",
  exact: EXACT,
  patterns: PATTERNS,
};

export const TURKISH: Table = {
  exact: new Map(),
  patterns: [],
};

const TABLES: Readonly<Record<Exclude<Lang, "en">, Table>> = {
  de: GERMAN,
  tr: TURKISH,
};

/**
 * The translation for one English text in the given table, or null when there is none. Spaces around the text
 * are kept, so a piece of a sentence next to a link keeps its gap. A long text made of two known pieces (the
 * exam note and the line on where the flow is computed) is found piece by piece.
 */
export function translate(text: string, table: Table = GERMAN): string | null {
  const lead = text.length - text.trimStart().length;
  const core = text.trim();
  if (core === "") return null;
  const whole = table.exact.get(core) ?? table.exact.get(text) ?? applyPatterns(core, table.patterns);
  if (whole !== null && whole !== undefined) {
    return table.exact.has(text) ? whole : text.slice(0, lead) + whole + text.slice(lead + core.length);
  }
  if (text.length > 200) {
    for (let cut = 1; cut < text.length; cut++) {
      const head = table.exact.get(text.slice(0, cut));
      if (head === undefined) continue;
      const tail = table.exact.get(text.slice(cut));
      if (tail !== undefined) return head + tail;
    }
  }
  return null;
}

function applyPatterns(text: string, patterns: readonly Rule[]): string | null {
  for (const [pattern, replace] of patterns) {
    const match = pattern.exec(text);
    if (match) return replace(...match.slice(1).map(group => group ?? ""));
  }
  return null;
}

const ATTRIBUTES = ["aria-label", "title", "placeholder"] as const;

export function localizeNode(node: Node, table: Table, lang?: Exclude<Lang, "en">): void {
  // translate="no" marks what is shown as written: a player's own name, for one.
  const host = node instanceof Element ? node : node.parentElement;
  if (host?.closest("[translate=no]")) return;
  if (node.nodeType === Node.TEXT_NODE) {
    const translated = translate(node.nodeValue ?? "", table);
    if (translated !== null && translated !== node.nodeValue) {
      node.nodeValue = translated;
      if (lang === "tr") node.parentElement?.setAttribute("lang", "tr");
    }
    return;
  }
  if (!(node instanceof Element)) return;
  // Code is not prose: style and script text stay as they are.
  if (node.tagName === "SCRIPT" || node.tagName === "STYLE") return;
  for (const name of ATTRIBUTES) {
    const value = node.getAttribute(name);
    const translated = value === null ? null : translate(value, table);
    if (translated !== null && translated !== value) {
      node.setAttribute(name, translated);
      if (lang === "tr") node.setAttribute("lang", "tr");
    }
  }
  Array.from(node.childNodes).forEach(child => localizeNode(child, table, lang));
}

/**
 * Puts the page into the selected language now and keeps it there: every text the code writes later is
 * translated as it lands. A translated text is not translated again (no translation is a key), so this
 * cannot loop.
 */
export function speak(root: HTMLElement, lang: Exclude<Lang, "en">): MutationObserver {
  const table = TABLES[lang];
  // Keep <html lang="en"> for Turkish until its table is filled, so Turkish casing rules do not turn English "i" into "İ".
  document.documentElement.lang = lang === "tr" ? "en" : lang;
  if (table.title) document.title = table.title;
  localizeNode(root, table, lang);
  const observer = new MutationObserver(records => {
    for (const record of records) {
      if (record.type === "characterData") localizeNode(record.target, table, lang);
      else if (record.type === "attributes") localizeNode(record.target, table, lang);
      else record.addedNodes.forEach(node => localizeNode(node, table, lang));
    }
  });
  observer.observe(root, {
    subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: [...ATTRIBUTES],
  });
  return observer;
}

/** The switch in the top bar: the other languages, kept for the next visit. */
export function addSwitch(nav: HTMLElement, lang: Lang): void {
  for (const other of LANGS) {
    if (other === lang) continue;
    const link = document.createElement("a");
    const url = new URL(location.href);
    url.searchParams.set("lang", other);
    link.href = url.pathname + url.search + url.hash;
    link.lang = other;
    link.hreflang = other;
    link.textContent = LABELS[other];
    link.addEventListener("click", () => localStorage.setItem(STORE_KEY, other));
    nav.append(link);
  }
}

/** Reads the language for this visit and applies it. English pages are left exactly as they are. */
export function startLanguage(): Lang {
  let stored: string | null = null;
  try { stored = localStorage.getItem(STORE_KEY); } catch { /* storage may be blocked; the browser decides */ }
  const lang = pickLang(location.search, stored, navigator.languages ?? [navigator.language]);
  if (lang !== "en") speak(document.body, lang);
  const nav = document.querySelector<HTMLElement>("nav.tabs");
  if (nav) addSwitch(nav, lang);
  return lang;
}
