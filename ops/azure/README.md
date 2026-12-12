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

## Installér en godkendt ændring

Brug gruppens testede Git-version. Begge værter skal have Docker Compose og en SSH-bruger, der kan køre Docker via `sudo -n`. SSH-konfigurationen har navnene `mbfood-app` og `mbfood-db`. DB-forbindelsen går via appmaskinen med `ProxyJump mbfood-app`. Gruppens nøgler opbevares på medarbejderens computer. Ved ny opsætning skal SSH-værternes offentlige nøgler bekræftes via Azure-kontrolplanet, og appens SSH-regel skal gælde den pågældende medarbejders adresse.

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

Ved den første opdatering til rolledemoen køres databaseinstallationen før appinstallationen. Den giver MB FOODs appkonto lov til at bruge midlertidige tabeller i sin egen database. Eksisterende handler bevares.

En helt ny database skal bruge adgangsfiler, som passer sammen på de to maskiner. `./ops/azure/settings.sh DB_PRIVAT_IP` opretter dette sæt lokalt. Ved normal opdatering bruges de eksisterende filer.

```sh
./ops/azure/installer.sh database
./ops/azure/installer.sh app
```

Installationen starter først PostgreSQL på databasemaskinen. Appmaskinen får kun appkontoens databaseadgang. Den får hverken databaseejerens kode eller DB-maskinens private SSH-nøgle. De almindelige startfiler til Docker genbruges på begge maskiner. DB-maskinens tillæg binder kun PostgreSQL til dens private IP.

## Se hvad der kører

```sh
ssh -F .platform-secrets/azure/ssh_config mbfood-app 'sudo -n docker ps --filter label=com.docker.compose.project=mbfood-platform-azure'
ssh -F .platform-secrets/azure/ssh_config mbfood-db 'sudo -n docker ps --filter label=com.docker.compose.project=mbfood-platform-azure'
```

Prøv et login og åbn kundens salgsordre. I Grafana kan du tjekke om appen svarer og åbne den særskilte oversigt over vareforløbet. Den aktive version findes under `~/mbfood-platform/aktiv` på hver maskine. Efter installation indeholder `version.txt` Git-udgangspunktet og leverancens kontrolsum. Adgangsfiler og databasevolumen bevares, når en ny appversion startes.

Hvis en appændring skal rulles tilbage, kan du tjekke den tidligere Git-version ud på din computer og køre appinstallationen igen. Tjek først, om den tidligere kode passer til den aktuelle databasestruktur. En kodeændring ruller ikke data tilbage.


## Start, stop og udgifter

Hvis kun MB FOOD skal holde pause, kan den driftsansvarlige stoppe de tre MB FOOD-containere på appmaskinen og slukke den særskilte DB-maskine. Aeris kan blive ved med at køre. Undlad at stoppe hele den delte appmaskine, mens andre i gruppen bruger den.

```sh
ssh -F .platform-secrets/azure/ssh_config mbfood-app 'cd ~/mbfood-platform/aktiv && sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env -f compose.app.yaml stop'
az vm deallocate -g vm-studiegruppe-linux_group -n vm-mbfood-db
```

Ved næste start køres de to Azure-startkommandoer ovenfor og dernæst følgende kommando på den delte maskine.

```sh
ssh -F .platform-secrets/azure/ssh_config mbfood-app 'cd ~/mbfood-platform/aktiv && sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env -f compose.app.yaml up -d --wait'
```

Studieabonnementet betaler for VM-kørsel og lagring. Deallokering stopper beregningstaksten for VM’en, mens disken bevares og fortsat kan koste penge. Gruppemedlemmer, der skal åbne deres egen tunnel, skal have deres egen godkendte offentlige SSH-nøgle og en begrænset SSH-regel fra deres arbejdsplads. Fordel den relevante approlle separat. [Microsofts forklaring af VM-tilstande og fakturering](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing)
