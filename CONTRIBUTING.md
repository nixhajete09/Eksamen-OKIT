# Sådan samarbejder vi

På GitHub har hver opgave et nummer, fx #17. Vi kalder den et *issue*. På [gruppens tavle](https://github.com/users/nixhajete09/projects/4/views/6) kan du se, hvem der har opgaven, hvor langt den er, og hvilket fælles mål den bidrager til. Det fælles mål kalder vi en *milepæl*.

## Når du skal udvikle

Hent udviklingsversionen med `git clone --branch dev https://github.com/nixhajete09/Eksamen-OKIT.git`. Åbn mappen i Codex med din egen GitHub-konto. Du skal have adgang til både repoet og tavlen for at kunne opdatere dem. Skriv fx `Læs AGENTS.md og tag issue #<nr> frem til en testet PR til dev.` Indsæt nummeret fra GitHub. [Agentens arbejdsgang](AGENTS.md)

## Hvad betyder kolonnerne på tavlen?

| Det står der på GitHub | Det betyder det for gruppen |
| --- | --- |
| Backlog | Vi har skrevet behovet ned. |
| Ready | Opgaven er klar til at tage. Vi ved, hvordan vi vil afprøve resultatet. På selve opgaven hedder denne status `Todo`. |
| In progress | Et medlem arbejder på opgaven sammen med sin agent. |
| In review | Ændringen venter på gennemgang, eller den er med i udviklingsversionen og venter på udgivelse. Se ændringsforslaget og den seneste besked i opgaven. |
| Done | Vi har afprøvet ændringen i den stabile version på `main` og lukket opgaven. Et spørgsmål kan afsluttes, når gruppen har accepteret svaret. |

## Når du skal godkende en ændring

Et ændringsforslag hedder en *pull request* (PR) på GitHub. Åbn PR’en og gentag den kontrol, som forfatteren beskriver. Skriv, hvad du så, eller hvad du ønsker rettet. Godkend den seneste ændring på GitHub, når den virker. Forslaget kan flettes ind, når et andet gruppemedlem har godkendt det, og de relevante kontroller er bestået.

## Når vi skal udgive en version

En gren (*branch*) lader os afprøve ændringer for sig. Vi samler gruppens arbejde i `dev`. Den stabile version ligger på `main`.

| Formål | Hvor starter vi? | Grenens navn | Hvor sender vi forslaget hen? |
| --- | --- | --- | --- |
| Ny funktion eller vejledning | `origin/dev` | `feature/<nr>-<emne>` | `dev` |
| Fejl fundet under udvikling | `origin/dev` | `bugfix/<nr>-<emne>` | `dev` |
| Planlagt udgivelse | Afprøvet version på `dev` | `release/<version>` | `main` |
| Hasterettelse til udgivet version | `origin/main` | `hotfix/<nr>-<emne>` | `main` |

Den udgivelsesansvarlige sammenligner forslaget med `main`, afprøver det og beskriver, hvordan gruppen kan vende tilbage til den forrige version. Skriv `Closes #<nr>` på sin egen linje for hver færdig opgave i PR’en til `main`. Efter udgivelsen kontrollerer gruppen versionen og kortene, mærker versionen med et Git-tag og sender eventuelle rettelser tilbage til `dev` via en PR. Hvis der samtidig er en ny udgivelse på vej, får den også de nødvendige hasterettelser. [Hvorfor vi arbejder sådan](docs/beslutninger/0001-arbejdsform.md)
