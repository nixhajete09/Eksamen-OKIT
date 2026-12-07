# GitFlow og Kanban

Vi bruger [Kanban-OKIT-eksamen](https://github.com/users/nixhajete09/projects/4) til opgaver og Git til versionshistorik. Gruppen har aftalt GitFlow og mindst én anden reviewer før merge. I vores variant hedder udviklingsbranchen `dev`. [Aftale i #5](https://github.com/nixhajete09/Eksamen-OKIT/issues/5) · [Beslutning og konsekvenser](docs/beslutninger/0001-arbejdsform.md)

## Ét issue følger ændringen

Milepælskortene M1–M9 giver overblik. Opret et nummereret issue i Eksamen-OKIT pr. teknisk ændring, også dokumentation og fejlrettelser. Find dubletter først. Tilføj issuet til projektet, vælg en ansvarlig og en milepæl. Brug [opgaveformularen](.github/ISSUE_TEMPLATE/opgave.yml). Ved manuel oprettelse kan du kopiere felterne.

| Status på tavlen | Hvornår flytter vi kortet? |
| --- | --- |
| Backlog | Behovet eller fejlen er registreret med en kilde eller et eksempel. |
| Ready | Ansvarlig, milepæl, afgrænsning, afhængigheder og observerbare acceptkriterier er aftalt. |
| In progress | Den ansvarlige tager opgaven og opretter en branch. Ved blokering noteres årsag, næste handling og ansvarlig i issuet. |
| In review | PR'en er klar med testresultater og link til issuet. Ved ændringsønsker går kortet tilbage til In progress. Efter merge i dev noteres commit og udestående release på kortet. |
| Done | Ændringen er verificeret på main, kriterierne er opfyldt og issuet lukket. For en ren afklaring er et dokumenteret og accepteret svar tilstrækkeligt. |

Kontrollér både status ved issue-titlen og feltet **Projects → Kanban-OKIT-eksamen → Status**. Tavlen følger projektfeltet. Ved oprettelsen af [#11](https://github.com/nixhajete09/Eksamen-OKIT/issues/11) satte en projektregel kortet i Backlog, mens issuet stod i In progress. Kontrollér derfor begge felter efter oprettelse, review og merge. Brug tavlens viste kapacitetsgrænser til at prioritere færdiggørelse. Arbejd videre på samme kort ved review.

## Brancher og retning

| Arbejde | Start | Branch | PR og afslutning |
| --- | --- | --- | --- |
| Funktion, analyse eller dokumentation | `origin/dev` | `feature/<issue>-<emne>` | PR til `dev` |
| Fejl under udvikling | `origin/dev` | `bugfix/<issue>-<emne>` | PR til `dev` |
| Planlagt frigivelse | Testet commit på `dev` | `release/<version>` | PR til `main`, tag den godkendte version og før rettelser tilbage til `dev` |
| Kritisk fejl i frigivet version | `origin/main` | `hotfix/<issue>-<emne>` | PR til `main`, nyt patch-tag og PR tilbage til `dev`. Opdatér også en aktiv release. |

`main` er den stabile standardbranch. `dev` samler godkendte ændringer. Brug små bogstaver, tal og bindestreger i emnet. Personligt ansvar fremgår af issue, commits og review. Start hver ny opgave fra den aktuelle basis, også hvis du har en ældre navnebranch.

### Eksempel fra opgave 11

Kør fra en ren arbejdsmappe ved opstart af en ny opgave. Erstat branch og nummer med dit eget. Hvis branchen allerede findes, så kontrollér ejer og historik og fortsæt på den aftalte branch.

```sh
git status -sb
git fetch origin
git switch --no-track -c feature/11-agentopsaetning origin/dev
# Arbejd på de aftalte filer, og kør relevante kontroller.
git add -- AGENTS.md CONTRIBUTING.md
git diff --cached --check
git diff --cached
git commit -m "Beskriv review og ansvar for agentopgaver (#11)"
git push -u origin HEAD
```

Alle committer eget arbejde løbende. Brug små commits, der forklarer ændringen og motivet. Ved delte ændringer angives faktiske bidragydere. Følg [AI-praksis](AGENTIC_SETUP.md). Synkronisér en delt branch med dens basis via merge, løs konflikter sammen med ejeren og test resultatet igen.

### Review og release

1. Kontrollér base og diff. Åbn en [PR](.github/pull_request_template.md) mod `dev` med fx `Refs #11`. Kontrollér, at linket til PR’en vises i issuets aktivitet. Tilføj det manuelt, hvis det mangler. En anden i gruppen kontrollerer acceptkriterier, forklaring, ændrede data, test og risiko. Nye commits efter godkendelse gennemgås igen.
2. Merge først efter mindst én anden persons godkendelse og beståede relevante kontroller. Bevar commit- og reviewhistorik. Notér den integrerede commit i issuet. Samme reviewregel gælder release, hotfix og tilbageførsel.
3. Opret release fra en aftalt `dev`-version. Frys funktionaliteten og medtag kun nødvendige rettelser. Gennemgå commits og kør `git diff origin/main HEAD` på releasebranchen. Hvis `main` har rettelser, der mangler i `dev`, afstem dem via en reviewet PR og opdatér kandidaten. Afprøv kandidaten og angiv tilbageføringsplan.
4. I PR'en til `main` bruges én linje med `Closes #<nummer>` pr. færdigt issue. GitHub fortolker lukkende nøgleord ved merge til standardbranchen. Tjek den faktiske version og kortenes status efter merge. Ved fejl genåbnes berørte issues, og seneste fungerende version bruges som udgangspunkt for gendannelse.
5. Tag den frigivne commit, fx `v0.1.0`. Før ændringer fra `main` tilbage med PR til `dev`, når der er forskelle. Registrér versions-ID og miljø separat, så alle kan se, hvilken version der faktisk blev kørt.

GitHub-skabelonerne bliver tilgængelige i brugerfladen efter merge til standardbranchen. Indtil da kan indholdet bruges direkte fra branchen. [GitHubs vejledning om issue-links](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue) · [GitFlow](https://nvie.com/posts/a-successful-git-branching-model/)
