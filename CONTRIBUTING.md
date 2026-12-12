# Få en ændring med

[AGENTS.md](AGENTS.md) beskriver samme arbejdsgang for gruppens medlemmer og deres agenter. Den, der gennemgår forslaget, følger prøvevejledningen i PR’en på den seneste version og skriver, hvad der skete. Efter godkendelse kan gruppen flette ændringen ind i `dev`.

Når gruppen vil udgive, åbner et medlem en PR fra `dev` til `main`. Kontrollér vareforløbet og login, før I godkender. GitHub Actions tester appen og kan udgive dens Docker-image. Den fælles installation har egne adgangskoder og bruger to virtuelle maskiner. [Sådan er løsningen bygget](ARCHITECTURE.md)
