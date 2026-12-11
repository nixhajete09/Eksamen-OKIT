# Samarbejde om MB FOOD

Start en ny udviklingsklon med `git clone --branch dev https://github.com/nixhajete09/Eksamen-OKIT.git`. Åbn repoets rod i Codex med din egen GitHub-konto og adgang til både repoet og [den tekniske tavle](https://github.com/users/nixhajete09/projects/4/views/6).

**Kom i gang.** Skriv fx `Læs AGENTS.md og tag issue #<nr> frem til en testet PR til dev.` Hvis du skal reviewe, så skriv `Gennemgå PR #<nr> og hjælp mig med at gentage testen.` Indsæt nummeret fra GitHub. Den fælles arbejdsgang står i [AGENTS.md](AGENTS.md).

## Hvad betyder status?

| Status | Hvad kan gruppen regne med? |
| --- | --- |
| Backlog | Behovet er registreret. |
| Ready | Opgaven har et resultat, der kan afprøves. På selve issuet hedder denne status `Todo`. |
| In progress | Et medlem og dets agent arbejder på opgaven. |
| In review | PR’en er klar til review, eller ændringen er integreret i `dev` og afventer release. Se PR’en og merge-commit i issuet. |
| Done | Ændringen er verificeret på `main`, og issuet er lukket. En ren afklaring kan afsluttes med gruppens accepterede svar i issuet. |

## Brancher og release

| Arbejde | Start | Branch | PR til |
| --- | --- | --- | --- |
| Funktion eller dokumentation | `origin/dev` | `feature/<nr>-<emne>` | `dev` |
| Fejl under udvikling | `origin/dev` | `bugfix/<nr>-<emne>` | `dev` |
| Planlagt release | Testet commit på `dev` | `release/<version>` | `main` |
| Kritisk fejl i en release | `origin/main` | `hotfix/<nr>-<emne>` | `main` |

Som reviewer gentager du den centrale kontrol og beskriver, hvad du observerede eller bad om at få rettet. Godkend den seneste ændring på GitHub. Et andet gruppemedlems godkendelse og beståede relevante kontroller kræves ved alle merges.

Ved release kontrollerer den releaseansvarlige forskellen til `main`, afprøver kandidaten og angiver, hvordan gruppen kan vende tilbage. Brug én linje med `Closes #<nr>` pr. færdigt issue i PR’en til `main`. Efter merge kontrolleres version, issues og kort. Tag den frigivne commit og før eventuelle rettelser tilbage til `dev` via PR. Afstem også en aktiv release efter hotfix. [Gruppens beslutning](docs/beslutninger/0001-arbejdsform.md)
