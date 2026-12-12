# MB FOOD på to maskiner i Azure

Åbn [platformen](http://localhost:18200), [Swagger](http://localhost:18200/docs) eller [Grafana](http://localhost:13200) fra den computer, der har SSH-adgang. De tre adresser går gennem en krypteret forbindelse til Azure. Log ind med en af platformens fem roller. Grafana har sin egen driftskonto.

| Virtuel maskine i Sweden Central | Opgave |
| --- | --- |
| `vm-studiegruppe-linux` | Kører webappen, Prometheus og Grafana i Docker-projektet `mbfood-platform-azure`. Aeris har sine egne containere og bruger de offentlige webporte. MB FOODs porte 8200 og 3200 lytter på maskinens localhost. |
| `vm-mbfood-db` | Kører PostgreSQL med en vedvarende disk. Databasen lytter på maskinens private adresse, port 5432. Dens firewall tillader PostgreSQL og SSH fra appmaskinens private adresse. |

## Åbn forbindelsen fra gruppens computer

Den private mappe `.platform-secrets/azure` indeholder SSH-konfigurationen og demoens adgangsfiler på den computer, der blev brugt til installationen. Bevar mappen privat. I `rollelogins` ligger én fil pr. rolle med dens navn og kode. Medarbejderen vælger rollen på login-siden. En driftsansvarlig kan genskabe filerne med `./ops/azure/rollekort.sh` og dele den enkelte rolles kode privat med dens bruger. Adgangsfiler og SSH-nøgler hører til på driftscomputerne. Grafanas bruger er `admin`. Dens kode står ved `MBFOOD_GRAFANA_PASSWORD` i den private `app.env`.

Hvis maskinerne er stoppet, skal en person med adgang til gruppens Azure-abonnement starte dem. Appmaskinen følger også gruppens eksisterende automatiske nedlukningsplan. Vent til begge er i gang, før tunnelen åbnes.

```sh
az vm start -g vm-studiegruppe-linux_group -n vm-mbfood-db
az vm start -g vm-studiegruppe-linux_group -n vm-studiegruppe-linux
ssh -NT -F .platform-secrets/azure/ssh_config -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:18200:127.0.0.1:8200 -L 127.0.0.1:13200:127.0.0.1:3200 mbfood-app
```

Lad terminalen være åben under demonstrationen. Ctrl+C lukker forbindelsen. Hvis adressen allerede er i brug, kan tunnelen være åben i forvejen. Åbn først platformen i browseren.

## Installér den godkendte app

1. **Vælg version.** Se, at gruppen har godkendt ændringen, og at den ønskede [CD-kørsel](https://github.com/nixhajete09/Eksamen-OKIT/actions/workflows/udgiv-platformen.yml) er grøn. Brug normalt `main`. Et versionsmærke som `v0.0.0-rc.47.2` kan bruges til en aftalt prøve.
2. **Kopiér kommandoen.** Kør `git fetch origin --tags` i projektmappen, hvis du mangler versionen. Kopiér hele linjen med `./ops/azure/installer.sh app` fra GitHubs **Summary**. Kør den på gruppens driftscomputer. GitHub har allerede udfyldt de to numre, der identificerer koden og Docker-pakken.
3. **Tjek resultatet.** Vent på beskeden om, at appen svarer og har forbindelse til databasen. Prøv login, åbn en ordre og sammenlign lagertallet i Grafana med tallet før skiftet. Skriv version og resultat på udgivelsens kort.

Ved en opdatering bliver der et kort ophold, mens Docker skifter appen og starter overvågningen. Vi vælger selv tidspunktet, da gruppen deler maskinen. GitHub Actions bruger ingen SSH-nøgle til Azure. Databasen og Aeris fortsætter i deres egne containere.

### Hvorfor to numre?

Git-nummeret vælger de tilhørende indstillinger til Docker og Grafana. Docker-nummeret identificerer præcis den Linux-pakke, som bestod prøven. Appmaskinen henter pakken fra GitHub Container Registry og sammenligner nummeret før og efter start. Ingen bygger appen igen. Hvis pakken mangler eller har et forkert nummer, stopper opdateringen før skiftet.

## Gå tilbage til den forrige app

Hvis opstarten eller kontrollen af `/health` fejler, forsøger scriptet straks at starte den hidtidige app igen. `/health` spørger også PostgreSQL på den anden maskine. Opdager I en fejl bagefter, kan I skifte tilbage med denne kommando.

```sh
./ops/azure/installer.sh rollback
```

Kontrollér bagefter version, login og lager igen. Den tidligere app ligger på maskinen, så rollback kan gennemføres uden at hente noget fra GitHub. `aktiv` og `forrige` bytter plads ved et vellykket skift. En gentagelse af selve installationen med samme version bevarer muligheden for at gå tilbage.

**Rollback gælder appen.** Nye handler, ændringer i tabeller og rettigheder bliver i databasen. Tjek derfor altid, at den gamle app kan læse den nye database. Tag en sikkerhedskopi før ændringer i databasen.

## Første opsætning og ændringer i databasen

På appmaskinen bruger vi Linux på AMD64, Docker med containerd og Docker Compose. Begge maskiner skal have en SSH-bruger, der kan køre Docker via `sudo -n`. Appmaskinen skal kunne hente pakken fra GitHub Container Registry. SSH-konfigurationen har navnene `mbfood-app` og `mbfood-db`. DB-forbindelsen går via appmaskinen med `ProxyJump mbfood-app`. Gruppens nøgler opbevares på medarbejderens computer. Ved ny opsætning skal SSH-værternes offentlige nøgler bekræftes via Azure-kontrolplanet, og appens SSH-regel skal gælde den pågældende medarbejders adresse.

På en ny driftscomputer kan en godkendt driftsansvarlig oprette `.platform-secrets/azure/ssh_config` med følgende to værter. Indsæt egne godkendte brugernavne, de faktiske hostnavne og stier til egne nøgler. Til en almindelig demonstration behøver kollegaen kun adgang til appmaskinen og sin rolle.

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

Hvis kun MB FOOD skal holde pause, kan den driftsansvarlige stoppe de tre MB FOOD-containere på appmaskinen og slukke den særskilte DB-maskine. Aeris kan blive ved med at køre. Undlad at stoppe hele den delte appmaskine, mens andre i gruppen bruger den.

```sh
ssh -F .platform-secrets/azure/ssh_config mbfood-app 'cd ~/mbfood-platform/aktiv && sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env --env-file image.env -f compose.app.yaml stop'
az vm deallocate -g vm-studiegruppe-linux_group -n vm-mbfood-db
```

Ved næste start køres de to Azure-startkommandoer ovenfor og dernæst følgende kommando på den delte maskine.

```sh
ssh -F .platform-secrets/azure/ssh_config mbfood-app 'cd ~/mbfood-platform/aktiv && sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env --env-file image.env -f compose.app.yaml up -d --no-build --wait'
```

Studieabonnementet betaler for VM-kørsel og lagring. Deallokering stopper beregningstaksten for VM’en, mens disken bevares og fortsat kan koste penge. Gruppemedlemmer, der skal åbne deres egen tunnel, skal have deres egen godkendte offentlige SSH-nøgle og en begrænset SSH-regel fra deres arbejdsplads. Fordel den relevante approlle separat. [Microsofts forklaring af VM-tilstande og fakturering](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing)
