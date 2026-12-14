# MB FOOD på Azure · demo på 5–8 minutter

Brug **én computer** til hele demoen. Én person starter og slukker. Skift rolle ved tastaturet, og tast selv jeres rollekoder. Hold koder og private nøgler ude af chatten.

## 1. Start

Åbn mappen `Eksamen-OKIT` i Codex eller en anden AI med terminaladgang. Kopiér én besked ad gangen.

**Første gang på en ny computer**

```text
Læs ops/azure/demo.md. Tjek min opsætning uden at starte noget.
Fortæl kort, hvad der mangler. Vis ingen koder eller nøgler.
```

En kopi fra GitHub giver ikke adgang til Azure. Mangler du adgang, så brug en computer, gruppen allerede har gjort klar, eller se **Ny computer** nedenfor.

**Når I er klar**

```text
Følg ops/azure/demo.md. Start MB FOOD på Azure.
Tjek, at appen kan nå databasen. Åbn login og Grafanas indkøbsoversigt i hver sin fane. Vi logger selv ind.
```

Hold forbindelsen åben. Hvis AI’en ikke kan åbne browseren, så åbn [login](http://localhost:18200/login) og [Grafana](http://127.0.0.1:13200/d/bi-december) på democomputeren.

## 2. Vis handlen

Vælg **Start demo som indkøber**. Log ind med rollekoden. Tjek, at der står **Demo · Prøvedata**. Så kan I øve uden at ændre det fælles lager.

| Rolle | Det gør du |
| --- | --- |
| Indkøber | Vælg **Se forslag til fiskefilet**. Vi forventer at sælge 240 og har 40. De 200 er allerede bestilt. Vælg **Indlæs 200 kasser fra en C5-fil** → **Vis prøvefil**. Sidste kasse forventes solgt 26. december og holder til den 31. Vælg **Godkend i øvelsen**. |
| Varemodtager | Find `C5-4711/1` på indkøb `I40002`. Vælg **Tjek leveringen**. Skriv `FISK-02`, tjek **200** kasser, og angiv udløbsdatoen **31.12.2026**. Vælg **Gem modtagelse**. |
| Lageransvarlig | Vælg **Placér FISK-02**. Skriv `Køl A3`, vælg **Klar til salg** og **Opdatér lagerparti**. |
| Salg | Skriv `120` og vælg **Opret ordre**. Vis, at `FISK-02` udløber først. Tjek **120** kasser. Vælg **Registrér udlevering**. |
| Økonomi | Tjek ordre `O58330`. Vælg **Åbn betalingen**, tjek **30.000 kr.** og vælg **Markér som betalt**. |

Prøvefilen viser, hvordan et køb fra C5 kan hentes uden at bestille igen. Vælg **Giv videre til …** ved hvert rolleskift. Den næste logger ind på samme skærm. Har du brug for stikord, så åbn **Hvad kan jeg fortælle undervejs?** nederst på siden.

**Vis kvitteringen.** Af de 200 kasser har kunden fået 120 og betalt 30.000 kr. Der er 80 tilbage i FISK-02 og 40 i FISK-01.

**Vil I også vise tavlen?** Vælg **Start forfra** på kvitteringen og **Tilbage til startsiden**. Log ind som **Varemodtager** under **Fælles lager**. Vis **Dagens leveringer** uden at gemme noget. De 200 kasser hører kun til øvelsen. En tom tavle betyder, at der hverken er åbne indkøb eller modtagelser i dag. Log ud igen.

**Slut i [Grafana](http://127.0.0.1:13200/d/bi-december).** Log ind som `indkoeb` med den [særskilte Grafana-kode](README.md#vis-indkøberens-tal). Vis **Bestil først** og **Kasser at bestille**. Sammenlign salgstallene fra 2025 med prognosen, og tjek holdbarheden nederst. Tallene gælder fælleslageret. De 200 kasser fra øvelsen ændrer dem ikke.

## 3. Sluk

Log ud af Grafana. Hvis kvitteringen stadig er åben, så vælg **Start forfra** for at logge Økonomi ud. Stopper I tidligere, så vælg **Afslut demo** og derefter **Log ud**.

Tjek med gruppen, at ingen bruger MB FOOD eller Aeris, som deler appmaskinen. Send først derefter denne besked.

```text
Ingen bruger MB FOOD eller Aeris længere. Følg ops/azure/demo.md.
Luk demoforbindelsen og sluk begge VM’er. Vis deres status fra Azure.
```

**Begge skal stå som `VM deallocated`** eller **Stopped (deallocated)** i [Azure](https://portal.azure.com/). Det gælder også efter en afbrudt prøve. At lukke browseren eller terminalen slukker ikke maskinerne.

<details>
<summary><strong>Ny computer · det aftaler I med gruppen</strong></summary>

- Brug dit eget login til gruppens Azure-abonnement. Din AI skal bruge Azure CLI (`az`) og OpenSSH (`ssh`). Log selv ind med `az login`. Du skal kunne se, starte og slukke begge VM’er. En anden i gruppen kan også styre dem via Azure-portalen.
- Få den driftsansvarlige til at godkende din **offentlige** SSH-nøgle og det netværk, du skal præsentere fra. Få hjælp til at bekræfte appmaskinens identitet og sætte `mbfood-app` op i `.platform-secrets/azure/ssh_config`. [Se eksemplet for appmaskinen](README.md#første-opsætning-og-ændringer-i-databasen). Du behøver hverken adgang til selve databasen eller Docker på din computer.
- Aftal, hvem der viser de fem roller. Få hver rollekode privat fra den driftsansvarlige. Test forbindelsen fra det rigtige netværk inden fremlæggelsen.

</details>

<details>
<summary><strong>Uden AI · sådan gør du selv i Azure</strong></summary>

1. Log på [Azure](https://portal.azure.com/). Find **Virtual machines** og ressourcegruppen `vm-studiegruppe-linux_group`. Vælg **Start** på `vm-mbfood-db`. Vent på **Running**. Gør det samme for `vm-studiegruppe-linux`.
2. Åbn en terminal i projektmappen, og kør SSH-linjen nedenfor. Lad terminalen stå åben. Det er normalt, at der ikke kommer mere tekst.
3. [Tjek forbindelsen](http://localhost:18200/health). Når du ser `{"status":"ok"}`, kan du [åbne login](http://localhost:18200/login) og følge trin 2.
4. Efter logout trykker du **Ctrl+C** i terminalen. Når begge maskiner er ledige, vælg **Stop** i Azure på appen først og derefter databasen. Opdatér listen, til begge viser **Stopped (deallocated)**.

```sh
ssh -NT -F .platform-secrets/azure/ssh_config -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -L 127.0.0.1:18200:127.0.0.1:8200 -L 127.0.0.1:13200:127.0.0.1:3200 mbfood-app
```

**Hvis login ikke åbner**, vent et minut og prøv forbindelsen igen. Ved adgangsfejl skal den driftsansvarlige hjælpe. Hvis I afbryder, så gå til trin 3 og kontrollér, hvad der stadig kører.

</details>

<details>
<summary><strong>Til AI’en på democomputeren</strong></summary>

Arbejd fra projektmappen. Følg kun den ønskede handling. Brug den installerede version. Undlad kodeændringer, installation, udgivelse og ændringer af adgang eller netværk. Lad brugeren selv logge ind. Åbn aldrig rollekort, miljøfiler eller private nøgler.

**Tjek** uden at starte noget. Kontrollér `az`, `ssh`, at den private konfigurationsfil findes, og at `mbfood-app` er sat op. Kontrollér Azure-login, abonnement og de to navne nedenfor. Vis kun maskinernes navne og status. Ved forkert abonnement eller manglende adgang, stop og forklar næste skridt. Først ved start kan du bekræfte selve forbindelsen.

```sh
az vm list -d -g vm-studiegruppe-linux_group --query "[].{Navn:name,Status:powerState}" -o table
```

**Start** efter tjekket. Notér, hvad der allerede kørte. Start kun de manglende maskiner i denne rækkefølge.

```sh
az vm start -g vm-studiegruppe-linux_group -n vm-mbfood-db
az vm start -g vm-studiegruppe-linux_group -n vm-studiegruppe-linux
```

Åbn SSH-forbindelsen fra afsnittet **Uden AI** i en terminal, der forbliver åben. Tjek `http://localhost:18200/health` for `{"status":"ok"}` og åbn `http://localhost:18200/login` samt `http://127.0.0.1:13200/d/bi-december`. Ved fejl, oplys hvad der kører, og hjælp brugeren med at slukke det, I har startet. Brug aldrig en ukendt forbindelse på en optaget port.

**Sluk** kræver ingen SSH-adgang. Luk kun jeres egen forbindelse. Tjek abonnement og status igen. Hvis andre stadig bruger en maskine, lad den køre og aftal, hvem der slukker. Når brugeren har bekræftet, at begge er ledige, kør følgende for de maskiner, der endnu ikke er deallokeret.

```sh
az vm deallocate -g vm-studiegruppe-linux_group -n vm-studiegruppe-linux
az vm deallocate -g vm-studiegruppe-linux_group -n vm-mbfood-db
```

Gentag statuskommandoen. Meld først begge slukket, når begge navne viser `VM deallocated`. Ved fejl eller manglende adgang, vis brugeren den manuelle vej i Azure. [Microsoft forklarer, hvornår betaling for køretid stopper](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing).

</details>
