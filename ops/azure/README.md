# MB FOOD på to maskiner i Azure

**Skal I vise den installerede app?** Følg [den korte guide til start, demo og nedlukning](demo.md). Resten af denne side er til den driftsansvarlige.

**[Åbn MB FOOD](https://mbfood.20-91-193-131.sslip.io/)** · [Design og UI](https://mbfood.20-91-193-131.sslip.io/design) · [Swagger](https://mbfood.20-91-193-131.sslip.io/docs)

Når begge maskiner kører, kan alle med linket åbne login, designgennemgangen og Swagger i browseren. Hver af de fem roller har sin egen kode. Grafana og testindbakken kræver en privat forbindelse.

| Virtuel maskine i Sweden Central | Opgave |
| --- | --- |
| `vm-studiegruppe-linux` | Kører webappen, Prometheus, Grafana og testindbakken Mailpit i Docker-projektet `mbfood-platform-azure`. Caddy deler den offentlige HTTPS-adgang mellem MB FOOD og Aeris ud fra adressen. MB FOODs porte 8200, 3200 og 8025 lytter kun på maskinens localhost. |
| `vm-mbfood-db` | Kører PostgreSQL med en vedvarende disk. Databasen lytter på maskinens private adresse, port 5432. Dens firewall tillader PostgreSQL og SSH fra appmaskinens private adresse. |

## Start maskinerne

Den ansvarlige starter først databasen og derefter appen. Spring en maskine over, hvis den allerede kører. Begge har automatisk nedlukning kl. 00.00 dansk tid. [Sluk altid selv efter brug](demo.md#3-sluk).

```sh
az vm start -g vm-studiegruppe-linux_group -n vm-mbfood-db
az vm start -g vm-studiegruppe-linux_group -n vm-studiegruppe-linux
```

## Tjek HTTPS

**Ved almindelig start** åbner du [MB FOOD](https://mbfood.20-91-193-131.sslip.io/) i browseren. Stop ved en certifikatadvarsel. Vælg **Start demo som Salg** og prøv skiftet til Lageransvarlig med prøvedata.

**Hvis Docker har genskabt webcontaineren** ved fx en opdatering eller en tilbageførsel, skal den driftsansvarlige først køre `~/mbfood-platform/private/https/web.sh https` på gruppens appmaskine. Hjælperen ligger på maskinen uden for Git og kobler den aktive version til Caddy igen. Gentag derefter browserprøven.

**Hvis Caddy er genskabt**, så kontrollér også MB FOODs værtsnavn og forbindelsen til webappen på Docker-netværket `mbfood-https`. Bevar Aeris’ opsætning og prøv begge adresser.

Adressen afhænger af den faste offentlige IP og navneopslaget hos `sslip.io`. Stop med at dele linket, inden IP-adressen frigives. Ved ændring af IP skal værtsnavnet i Caddy, appens opsætning og de delte links opdateres.

## Åbn forbindelsen fra gruppens computer

Brug SSH til Grafana, Mailpit og intern kontrol. Den private mappe `.platform-secrets/azure` på driftscomputeren indeholder SSH-opsætningen og adgangsfilerne. I `rollelogins` ligger ét kort pr. rolle. Den driftsansvarlige kan genskabe kortene med `./ops/azure/rollekort.sh` og dele hver kode privat. Grafanas driftsbruger er `admin`. Dens kode står ved `MBFOOD_GRAFANA_PASSWORD` i den private `app.env`.

```sh
ssh -NT -F .platform-secrets/azure/ssh_config -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:18200:127.0.0.1:8200 -L 127.0.0.1:13200:127.0.0.1:3200 \
  -L 127.0.0.1:18025:127.0.0.1:8025 mbfood-app
```

Hold terminalen åben. **Ctrl+C** lukker forbindelsen. Hvis en port er optaget, skal I først bekræfte, hvilken forbindelse der bruger den.

[Det interne tjek](http://localhost:18200/health) viser `{"status":"ok"}`, når appen kan nå databasen. Caddy holder `/health` og `/metrics` private. Tjek derfor altid det offentlige login separat. [Login via SSH](http://localhost:18200/login) kan bruges som reserve.

## Vis indkøberens tal

Åbn [Indkøb til december](http://127.0.0.1:13200/d/bi-december) gennem tunnelen ovenfor. Log ind med `indkoeb` og koden ved `MBFOOD_BI_PASSWORD` i den private `app.env`. Indkøberen har sin egen organisation i Grafana med én datakilde. Databasen giver kun læseadgang til tabellen `mb_indkoeb_bi`. Grafana og appen bruger den eksisterende private forbindelse til databasen.

Den tidligste bestillingsfrist står øverst. Hvis fristerne er ens, kommer varen med længst leveringstid først. Brug fælleslageret til et køb, og vent 15 sekunder på, at Grafana genindlæser tallene. Se opdateringstidspunktet i nederste tabel. Appen fornyer tallene ved start, ved dagens første forespørgsel og ved lagerændringer. Året ved varen følger dansk kalender. En kasse kan stå på lageret i januar og udløbe før december. Den guidede øvelse har egne data og ændrer aldrig indkøbsoversigten.

## Hvem får alarmen?

Efter installationen kan I åbne [testindbakken på appmaskinen](http://127.0.0.1:18025) gennem tunnelen ovenfor. Mailpit sender intet videre. [Afprøv alarmen lokalt](../../docs/drift.md#hvornår-sender-grafana-en-alarm), så I sparer Azure-kredit og undgår at afbryde fælles drift.

Sæt `MBFOOD_GRAFANA_URL=http://localhost:13200` i appmaskinens private `settings.env` før installationen. Så peger links i mailen på [Grafana via tunnelen](http://localhost:13200). Ellers peger de på den lokale port 3200.

**Rigtig mail senere.** Den driftsansvarlige kan angive `MBFOOD_SMTP_HOST` (server og port med STARTTLS), `MBFOOD_SMTP_USER`, `MBFOOD_SMTP_PASSWORD`, `MBFOOD_SMTP_FROM` og `MBFOOD_ALERT_EMAIL` (modtager) i samme private fil. Genskab Grafana med Docker Compose og afprøv leveringen med den aftalte modtager. Hold koderne ude af Git.

## Tag en sikkerhedskopi

### Fra Azure til gruppens computer

Brug driftscomputeren med lokal Docker og SSH-adgang til `mbfood-db` via `mbfood-app`. Et almindeligt rollelogin er ikke nok. Vælg et tidspunkt, hvor begge maskiner allerede er tændt, og ingen registrerer handler.

```sh
./ops/azure/installer.sh hent-backup
```

1. Computeren henter en ny kopi gennem SSH. Kommandoen starter ingen VM’er og ændrer ingen handler.
2. Docker gendanner filen i en tom lokal database uden netadgang. Vi sammenligner handelstabellerne med Azure og tjekker også indkøbsudtrækket, når det findes. Testdatabasen fjernes bagefter.
3. Vent på **Alle handelstabeller stemmer efter gendannelse** og stien til `mbfood.dump`. Ved fejl fjernes den ufærdige fil. Behold den seneste godkendte kopi, og prøv igen, når forbindelsen er stabil, og lageret er i ro.

På en Mac med FileVault ligger hver kopi i sin egen mappe under `~/MB-FOOD-backup`. Selve filen har ingen adgangskode. På andre computere skal du først sætte `MBFOOD_BACKUP_DIR` til en fuld sti på et privat, krypteret drev. Vælg en mappe uden synkronisering, uden for Git og Drev. Del aldrig filen i en chat.

Kør kommandoen igen efter vigtige ændringer. Den seneste kopi indeholder kun det, der var gemt på det tidspunkt. Følg [gruppens vejledning til at slukke](demo.md#3-sluk), hvis I er færdige med begge maskiner.

### Kun på databasemaskinen

Kør `./ops/azure/installer.sh backup` fra gruppens driftscomputer før databaseændringer. Vælg et tidspunkt, hvor ingen registrerer handler.

1. Databasemaskinen gemmer en kopi og gendanner den i en tom PostgreSQL-container uden netadgang.
2. Scriptet sammenligner indholdet i handelstabellerne og et eventuelt indkøbsudtræk og viser antal kasser, historikposter og betalte ordrer. Ved forskelle stopper prøven. Originalen er uændret.
3. Testcontaineren fjernes. Ved succes viser scriptet stien til `mbfood.dump` under `~/mbfood-platform/private/` på databasemaskinen.

### Billig separat backup

Kopien ligger på databasemaskinen. Mister vi den, kan vi også miste kopien. Til eksamen anbefaler vi at hente den kontrollerede `mbfood.dump` via den eksisterende SSH-forbindelse, mens maskinerne allerede kører. Gem den på et privat, krypteret drev, og afprøv gendannelse fra den hentede fil, før drevet frakobles. Det kræver ingen ny Azure-tjeneste. Hold kopien ude af Git og bilagsmappen.

Et alternativ er en privat lagerkonto i Azure Blob Storage. Med [Microsofts listepriser i Sweden Central](https://prices.azure.com/api/retail/prices?currencyCode=%27DKK%27&%24filter=armRegionName%20eq%20%27swedencentral%27%20and%20serviceName%20eq%20%27Storage%27%20and%20skuName%20eq%20%27Hot%20LRS%27) koster 1 GB samlet i en måned, 100 skrivninger og 10 læsninger ca. 0,13 kr. (Hot LRS, december 2026). Det er et eksempel uden eventuel nettrafik og andre ydelser. Ingen af de to løsninger er sat op automatisk.

## Pas på rollekoderne

- **Del.** Giv hver medarbejder sit eget rollekort via en privat kanal. Hold koder, nøgler og billeder af dem ude af GitHub, chat og rapport.
- **Skift.** Hvis en kode er delt for bredt, så lav en ny i en adgangskodeadministrator. Ret kun den valgte `MBFOOD_PASSWORD_…` i driftscomputerens private `app.env` og i `~/mbfood-platform/private/settings.env` på appmaskinen. Ved mistanke om misbrug skal den driftsansvarlige også skifte `MBFOOD_SESSION_KEY` begge steder. Det logger alle ud ved genstart.
- **Tag i brug.** På gruppens appmaskine bruger du [HTTPS-hjælperen](#tjek-https) til at opdatere webappen. Kommandoen nedenfor gælder kun installationer uden Caddy. Kør så `./ops/azure/rollekort.sh` på driftscomputeren, prøv den nye kode på login-siden og udskift det gamle rollekort.

```sh
cd ~/mbfood-platform/aktiv
sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env \
  --env-file image.env -f compose.app.yaml up -d --no-deps --no-build --wait web
```

## Aktivér Indkøb på en ældre installation

Gør dette én gang efter godkendelse af udgivelsen. Nyinstallationer får koderne ved første opsætning. Appmaskinen skal have Python 3 til den lokale Grafana-opsætning.

1. Hent en sikkerhedskopi med `./ops/azure/installer.sh hent-backup`.
2. Kør `./ops/azure/installer.sh indkoeb` på driftscomputeren med de oprindelige adgangsfiler. Det tilføjer to tilfældige koder. Databasekoden sendes til begge maskiner via SSH. Grafana-brugerens kode sendes kun til appmaskinen.
3. Kør `./ops/azure/installer.sh database GITNUMMER` med Git-nummeret fra CD. Databasen får en særskilt læsekonto. Det kan kort afbryde forbindelsen til databasen.
4. Installér appen som beskrevet nedenfor. Kontrollér både rollelogin og indkøbsoversigten. Ved tilbageførsel til en app uden BI skal I se bort fra oversigten, da den gamle app ikke opdaterer den.

## Installér den godkendte app

1. **Vælg version.** Se, at gruppen har godkendt ændringen, og at den ønskede [CD-kørsel](https://github.com/nixhajete09/Eksamen-OKIT/actions/workflows/udgiv-platformen.yml) er grøn. Brug normalt `main`. Et versionsmærke som `v0.0.0-rc.47.2` kan bruges til en aftalt prøve.
2. **Kopiér kommandoen.** Kør `git fetch origin --tags` i projektmappen, hvis du mangler versionen. Kopiér hele linjen med `./ops/azure/installer.sh app` fra GitHubs **Summary**. Kør den på gruppens driftscomputer. GitHub har allerede udfyldt de to numre, der identificerer koden og Docker-pakken.
3. **Tjek resultatet.** Vent på beskeden om, at appen svarer og har forbindelse til databasen. [Tjek HTTPS efter skiftet](#tjek-https), åbn en ordre og sammenlign lagertallet i Grafana med tallet før skiftet. Skriv version og resultat på udgivelsens kort.

Ved både installation og rollback tjekker scriptet, at hurtiglogin er slået fra. En gæst skal logge ind. Salg skal kunne se kunde K28475, mens Lager skal afvises. Gentag prøven uden at skifte version med `./ops/azure/installer.sh tjek`.

Ved en opdatering bliver der et kort ophold, mens Docker skifter appen og starter overvågningen. Vi vælger selv tidspunktet, da gruppen deler maskinen. GitHub Actions bruger ingen SSH-nøgle til Azure. Databasen og Aeris fortsætter i deres egne containere.

### Hvorfor to numre?

Git-nummeret vælger de tilhørende indstillinger til Docker og Grafana. Docker-nummeret identificerer præcis den Linux-pakke, som bestod prøven. Appmaskinen henter pakken fra GitHub Container Registry og sammenligner nummeret før og efter start. Ingen bygger appen igen. Hvis pakken mangler eller har et forkert nummer, stopper opdateringen før skiftet.

## Gå tilbage til den forrige app

Hvis opstarten, forbindelsen til databasen eller adgangsprøven fejler ved versionsskift, forsøger scriptet straks at starte den hidtidige app igen. Opdager I en fejl bagefter, kan I skifte tilbage med denne kommando.

```sh
./ops/azure/installer.sh rollback
```

Kontrollér bagefter version, [HTTPS og rolleskift](#tjek-https) samt lager igen. Den tidligere app ligger på maskinen, så rollback kan gennemføres uden at hente noget fra GitHub. `aktiv` og `forrige` bytter plads ved et vellykket skift. En gentagelse af selve installationen med samme version bevarer muligheden for at gå tilbage.

**Rollback gælder appen.** Nye handler, ændringer i tabeller og rettigheder bliver i databasen. Tjek derfor altid, at den gamle app kan læse den nye database. Tag en sikkerhedskopi før ændringer i databasen.

## Første opsætning og ændringer i databasen

På appmaskinen bruger vi Linux på AMD64, Docker med containerd og Docker Compose. Begge maskiner skal have en SSH-bruger, der kan køre Docker via `sudo -n`. Appmaskinen skal kunne hente pakken fra GitHub Container Registry. SSH-konfigurationen har navnene `mbfood-app` og `mbfood-db`. DB-forbindelsen går via appmaskinen med `ProxyJump mbfood-app`. Gruppens nøgler opbevares på medarbejderens computer. Ved ny opsætning skal SSH-værternes offentlige nøgler bekræftes via Azure-kontrolplanet, og appens SSH-regel skal gælde den pågældende medarbejders adresse.

På en ny driftscomputer kan en godkendt driftsansvarlig oprette `.platform-secrets/azure/ssh_config` med følgende to værter. Indsæt egne godkendte brugernavne, de faktiske hostnavne og stier til egne nøgler. En gæst, der kun skal prøve appen, skal blot have HTTPS-linket og sin rollekode.

```sshconfig
Host mbfood-app
  HostName APPENS_OFFENTLIGE_ADRESSE
  User DIN_APPBRUGER
  IdentityFile ~/.ssh/DIN_APPNOEGLE
  IdentitiesOnly yes
  StrictHostKeyChecking yes

Host mbfood-db
  HostName DB_PRIVAT_IP
  User DIN_DBBRUGER
  IdentityFile ~/.ssh/DIN_DBNOEGLE
  ProxyJump mbfood-app
  IdentitiesOnly yes
  StrictHostKeyChecking yes
```

Første gang opretter `./ops/azure/settings.sh DB_PRIVAT_IP` adgangsfilerne på driftscomputeren. Hver maskine får kun sin egen fil. Appen får sin egen databasekonto. Databaseejerens kode bliver hos databasen. Ved opdateringer beholder begge maskiner de eksisterende adgangsfiler.

Ved ny opsætning køres `./ops/azure/installer.sh database GITNUMMER` før appen. Erstat GITNUMMER med det første nummer fra appkommandoen. På ældre installationer kræver rolledemoen, at den driftsansvarlige har godkendt [rettigheden til midlertidige tabeller](../database/demo.sql). Det er allerede gjort på gruppens database. Spring databasetrinnet over ved almindelige appopdateringer.

## Se hvad der kører

```sh
ssh -F .platform-secrets/azure/ssh_config mbfood-app 'sudo -n docker ps --filter label=com.docker.compose.project=mbfood-platform-azure'
ssh -F .platform-secrets/azure/ssh_config mbfood-db 'sudo -n docker ps --filter label=com.docker.compose.project=mbfood-platform-azure'
```

Åbn `~/mbfood-platform/aktiv/version.txt` på appmaskinen for at se Git-nummer og Docker-nummer. [Installationsscriptet](installer.sh) vælger versionen. [Scriptet på appmaskinen](skift.sh) kontrollerer og skifter den.

## Start, stop og udgifter

Ved en almindelig demo følger I [trin 3 i demoguiden](demo.md#3-sluk). Brug kun fremgangsmåden herunder, hvis Aeris skal køre videre.

Hvis kun MB FOOD skal holde pause, kan den driftsansvarlige stoppe de fire MB FOOD-containere på appmaskinen (app, Prometheus, Grafana og Mailpit) og slukke den særskilte DB-maskine. Aeris kan blive ved med at køre. Undlad at stoppe hele den delte appmaskine, mens andre i gruppen bruger den.

Kommandoen stopper også testindbakken. Skifter I tilbage til en version fra før Mailpit, så tjek med [oversigten ovenfor](#se-hvad-der-kører), om testindbakken stadig kører. Stop i så fald kun `mbfood-platform-azure-mailpit-1` på appmaskinen.

```sh
ssh -F .platform-secrets/azure/ssh_config mbfood-app 'cd ~/mbfood-platform/aktiv && sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env --env-file image.env -f compose.app.yaml stop'
az vm deallocate -g vm-studiegruppe-linux_group -n vm-mbfood-db
```

Ved næste start køres de to Azure-startkommandoer ovenfor og dernæst følgende kommando på den delte maskine.

```sh
ssh -F .platform-secrets/azure/ssh_config mbfood-app 'cd ~/mbfood-platform/aktiv && sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env --env-file image.env -f compose.app.yaml up -d --no-build --wait'
```

[Tjek HTTPS og rolleskift](#tjek-https) efter den manuelle start.

Studieabonnementet betaler for VM-kørsel og lagring. Deallokering stopper beregningstaksten for VM’en, mens disken bevares og fortsat kan koste penge. Gruppemedlemmer, der skal åbne deres egen tunnel, skal have deres egen godkendte offentlige SSH-nøgle og en begrænset SSH-regel fra deres arbejdsplads. Fordel den relevante approlle separat. [Microsofts forklaring af VM-tilstande og fakturering](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing)
