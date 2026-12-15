# MBflow på Azure · demo på 5–8 minutter

**[Åbn MBflow](https://mbfood.20-91-193-131.sslip.io/)** · [Design og UI](https://mbfood.20-91-193-131.sslip.io/design) · [Swagger](https://mbfood.20-91-193-131.sslip.io/docs)

**Skal du prøve demoen?** Når gruppen har startet begge maskiner, kan du åbne linket i din browser og gå til [trin 2](#2-vis-handlen). Brug samme browser gennem hele øvelsen. Du skal kun bruge rollekoderne, som gruppen deler privat. Stop før login, hvis browseren advarer om certifikatet.

## 1. Start

Aftal, hvem der starter og slukker. Start først databasen og derefter appen. Vent, til [login](https://mbfood.20-91-193-131.sslip.io/) vises. Grafana er privat og vises fra en computer med SSH-adgang.

Hvis I bruger Codex, så åbn mappen `Eksamen-OKIT` og kopiér én besked ad gangen. Den manuelle vejledning står under **Uden AI** nederst.

**Første gang på en ny computer**

```text
Læs ops/azure/demo.md. Tjek min opsætning uden at starte noget.
Fortæl kort, hvad der mangler. Vis ingen koder eller nøgler.
```

**Når I er klar**

```text
Følg ops/azure/demo.md. Start MBflow på Azure.
Åbn login via HTTPS. Hvis denne computer har SSH-adgang, så tjek også forbindelsen til databasen og åbn Grafanas indkøbsoversigt i en anden fane. Vi logger selv ind.
```

Hvis I viser [Grafana](http://127.0.0.1:13200/d/bi-december), så hold SSH-forbindelsen åben på den computer.

## 2. Vis handlen

Vælg **Start demo som Salg** og log ind med rollekoden. Tjek, at der står **Demo · Prøvedata**. Efter hver rolles sidste handling viser login automatisk den næste rolle. Den næste medarbejder logger ind med sin egen kode.

| Rolle | Det gør du |
| --- | --- |
| Salg | Havnekøkkenet ønsker 22 kasser fiskefilet den 26. december. Vi har 4. Send forespørgslen til Indkøb. |
| Lageransvarlig | Vælg **Oksekød (halal)** og bed om 26 kasser til den 19. december. |
| Indkøber | Afvis forespørgslen om oksekød, fordi leveringen først kan komme den 22. december. Godkend assistentens forslag på 20 kasser fiskefilet. Bekræft derefter, at det dækker Salgs behov. |
| Varemodtager | Modtag de 20 kasser. Registrér `FISK-02` med udløb **23.01.2027**. |
| Lageransvarlig | Placér de to paller i `Køl A2` og `Køl B3`. Vælg **Klar til salg**. |
| Salg | Opret ordren fra `F70001`. Udlevér 20 fra `FISK-02` og 2 fra `FISK-01` i den rækkefølge, fordi `FISK-02` udløber først. |
| Økonomi | Tjek ordre `O58330` og markér betaling `B60002` på **5.500 kr.** som betalt. |

**Vis resultatet.** Kunden har fået 22 kasser. De 2 på lager dækker resten af månedens forventede salg på 24.

**Vil I også vise C5?** Vælg **Start forfra** på kvitteringen og derefter **Prøv C5-import** på login. I denne separate øvelse er 200 kasser allerede bestilt. Vis, hvordan Indkøber henter købet fra en prøvefil.

**Vil I vise tavlen?** Log ind som **Varemodtager** under **Fælles lager**. Vis **Dagens leveringer** uden at gemme noget. Log ud igen.

**Vil I vise indkøbsplanen?** Åbn [Grafana](http://127.0.0.1:13200/d/bi-december) på computeren med SSH-forbindelsen. Log ind som `indkoeb` med den [særskilte Grafana-kode](README.md#vis-indkøberens-tal). Vis **Bestil først** og **Kasser at bestille**. Sammenlign salgstallene fra 2025 med prognosen, og tjek holdbarheden nederst. Tallene gælder fælleslageret. Øvelserne ændrer dem ikke.

## 3. Sluk

På kvitteringen vælger I **Start forfra** for at logge Økonomi ud. Stopper I tidligere, så vælg **Afslut demo**. Hvis I lander på fælleslageret efter C5-øvelsen, skal I også vælge **Log ud**. Log ud af Grafana, hvis I har vist det.

Tjek med gruppen, at ingen bruger MBflow eller Aeris, som deler appmaskinen. Send først derefter denne besked.

```text
Ingen bruger MBflow eller Aeris længere. Følg ops/azure/demo.md.
Luk vores eventuelle SSH-forbindelse og sluk begge VM’er. Vis deres status fra Azure.
```

**Begge skal stå som `VM deallocated`** eller **Stopped (deallocated)** i [Azure](https://portal.azure.com/). Det gælder også efter en afbrudt prøve. At lukke browseren eller terminalen slukker ikke maskinerne.

<details>
<summary><strong>Ny computer · det aftaler I med gruppen</strong></summary>

- **Vis appen.** Brug en almindelig browser og rollekoderne. Prøv linket fra det netværk, I vil bruge til fremlæggelsen.
- **Start og sluk.** Den ansvarlige skal have adgang til begge maskiner i Azure. Brug portalen eller Azure CLI (`az`). Log selv ind med `az login`, hvis Codex skal hjælpe.
- **Vis Grafana eller brug reserveadgangen.** Den ansvarlige skal have OpenSSH (`ssh`) og en godkendt offentlig nøgle og netværksadresse. Få hjælp til at bekræfte appmaskinens identitet og sætte `mbfood-app` op i `.platform-secrets/azure/ssh_config`. [Se eksemplet for appmaskinen](README.md#første-opsætning-og-ændringer-i-databasen).

</details>

<details>
<summary><strong>Uden AI · sådan gør du selv i Azure</strong></summary>

1. Log på [Azure](https://portal.azure.com/). Find **Virtual machines** og ressourcegruppen `vm-studiegruppe-linux_group`. Vælg **Start** på `vm-mbfood-db`. Vent på **Running**. Gør det samme for `vm-studiegruppe-linux`.
2. Åbn [MBflow](https://mbfood.20-91-193-131.sslip.io/) og følg [trin 2](#2-vis-handlen). Hvis I også vil vise Grafana, så kør SSH-kommandoen nedenfor i projektmappen og lad terminalen stå åben.
3. Log ud, og luk en eventuel SSH-forbindelse med **Ctrl+C**. Tjek, at ingen bruger MBflow eller Aeris. Vælg **Stop** i Azure på appen først og derefter databasen. Opdatér listen, til begge viser **Stopped (deallocated)**.

```sh
ssh -NT -F .platform-secrets/azure/ssh_config -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -L 127.0.0.1:18200:127.0.0.1:8200 -L 127.0.0.1:13200:127.0.0.1:3200 mbfood-app
```

**Hvis login ikke åbner**, så tjek, at begge maskiner kører, vent et minut og prøv igen. Med SSH-forbindelsen ovenfor kan den ansvarlige [tjekke forbindelsen til databasen](http://localhost:18200/health) og bruge [login via SSH](http://localhost:18200/login) som reserve. Bed den driftsansvarlige [tjekke HTTPS](README.md#tjek-https), før I deler linket igen. Hvis I afbryder, så følg [trin 3](#3-sluk).

</details>

<details>
<summary><strong>Til AI’en på democomputeren</strong></summary>

Arbejd fra projektmappen. Følg kun den ønskede handling. Brug den installerede version. Undlad kodeændringer, installation, udgivelse og ændringer af adgang eller netværk. Lad brugeren selv logge ind. Åbn aldrig rollekort, miljøfiler eller private nøgler.

**Tjek** uden at starte noget. Til start og stop kontrollerer du `az`, Azure-login, abonnement og de to maskinnavne nedenfor. Vis kun navne og status. Ved forkert abonnement eller manglende Azure-adgang, stop og forklar næste skridt. Til Grafana og intern kontrol skal du også tjekke `ssh` og opsætningen af `mbfood-app`. Manglende SSH-adgang forhindrer ikke en demo i browseren.

```sh
az vm list -d -g vm-studiegruppe-linux_group --query "[].{Navn:name,Status:powerState}" -o table
```

**Start** efter tjekket. Notér, hvad der allerede kørte. Start kun de manglende maskiner i denne rækkefølge.

```sh
az vm start -g vm-studiegruppe-linux_group -n vm-mbfood-db
az vm start -g vm-studiegruppe-linux_group -n vm-studiegruppe-linux
```

Åbn [MBflow via HTTPS](https://mbfood.20-91-193-131.sslip.io/) og tjek, at login vises uden certifikatadvarsel. Stop ved en advarsel. Lad brugeren logge ind.

Når intern kontrol eller Grafana er ønsket og SSH er sat op, så åbn forbindelsen fra **Uden AI**. Brug aldrig en ukendt forbindelse på en optaget port. Tjek `http://localhost:18200/health` for `{"status":"ok"}` og åbn [Grafana](http://127.0.0.1:13200/d/bi-december) efter behov. Hold terminalen åben. Oplys hvilke kontroller du kunne gennemføre. Ved fejl, oplys hvad der kører og hjælp brugeren med at slukke det, I har startet.

**Sluk** kræver ingen SSH-adgang. Luk kun jeres egen forbindelse. Tjek abonnement og status igen. Hvis andre stadig bruger en maskine, lad den køre og aftal, hvem der slukker. Når brugeren har bekræftet, at begge er ledige, kør følgende for de maskiner, der endnu ikke er deallokeret.

```sh
az vm deallocate -g vm-studiegruppe-linux_group -n vm-studiegruppe-linux
az vm deallocate -g vm-studiegruppe-linux_group -n vm-mbfood-db
```

Gentag statuskommandoen. Meld først begge slukket, når begge navne viser `VM deallocated`. Ved fejl eller manglende adgang, vis brugeren den manuelle vej i Azure. [Microsoft forklarer, hvornår betaling for køretid stopper](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing).

</details>
