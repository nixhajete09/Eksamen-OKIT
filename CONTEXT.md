# Hvorfor følger vi kasserne?

Når en leverandør kun afleverer en del af en ordre, har lageret og indkøb brug for det samme svar. På vores eksempelordre er der bestilt 20 kasser fiskefilet. Lageret tæller 18 ved modtagelsen. Indkøb kan åbne ordren, se de 2 kasser, der mangler, og følge op hos leverandøren.

Den 11. december 2026 valgte vi det som første forløb i prototypen. Det er let at afprøve med én vare, hele kasser og opdigtede oplysninger. Den første udgave gemmer partinummer og antal, så begge medarbejdere kan finde leveringen igen. [Prøv eksemplet](README.md) · [Opgaven om dellevering](https://github.com/nixhajete09/Eksamen-OKIT/issues/17)

## Hvilke spørgsmål kommer bagefter?

- **Lageret.** Hvor mange af de modtagne kasser kan vi love en kunde? Den lokale demo viser nu, hvilke partier der står til kontrol, og hvor mange kasser der allerede er reserveret. [Prøv lagerforløbet](README.md)
- **Indkøb.** Hvornår skal vi bestille flere kasser? Appen vurderer nu behovet ud fra forbrug, lager, åbne ordrer og leveringstid. Indkøberen tager stilling ved usikkerhed eller større køb. [Følg en ny ordre](README.md)
- **Gruppen.** Kan en anden medarbejder gennemføre forløbet i en fælles prøveversion? Vi vil også vise, at vi kan gendanne oplysningerne, hvis noget går galt.

[Målene for lager, indkøb og fælles afprøvning](PLANS.md)

## Hvordan vælger vi opgaver?

Gruppens interne behovsliste har 17 punkter, B01–B17. Når vi bruger et punkt, skriver vi dets nummer i GitHub-opgaven og beskriver situationen med et eksempel, som alle kan læse. Oprindelige bilag og personoplysninger bliver i gruppens interne arbejdsrum.

Inden vi vælger en løsning, undersøger vi, hvem der skal træffe beslutningen, hvilke oplysninger personen har, og hvad der allerede virker. Vi skelner mellem det, vi har set, det, en medarbejder har fortalt, og det, vi stadig vil undersøge. Et billede af én dellevering kan fx vise problemet. For at sige, hvor ofte det opstår, skal vi se på flere leveringer over en aftalt periode.

Vi skriver, hvorfor vi valgte løsningen, og hvilket alternativ vi overvejede. Et andet gruppemedlem prøver det vigtigste eksempel og undersøger også, hvad der sker ved en fejl. Når en ændring er klar, kan gruppen følge begrundelsen, prøven og godkendelsen på GitHub. [Sådan samarbejder vi](CONTRIBUTING.md) · [Vores beslutning om arbejdsformen](docs/beslutninger/0001-arbejdsform.md)
