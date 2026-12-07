# 0001 · GitFlow og Kanban for tekniske ændringer

**7. december 2026 · M1** · GitFlow og en anden reviewer er aftalt i [#5](https://github.com/nixhajete09/Eksamen-OKIT/issues/5). Den konkrete udmøntning er til review i [#11](https://github.com/nixhajete09/Eksamen-OKIT/issues/11).

**Behov.** Gruppen skal kunne vise, hvem der ændrede hvad, hvad der blev afprøvet, og hvornår en version blev klar til demo. Vi har både en udviklingsbranch og en stabil version. En opgave kan være integreret, mens demoen stadig bygger på en tidligere version.

**Valg.** Ét nummereret issue på den fælles tavle og én kortlivet opgavebranch. Vi samler arbejdet i `dev`. En releasebranch gør det muligt at teste en bestemt kandidat, mens nye opgaver kan fortsætte. Hver PR kræver en anden persons godkendelse. Agentens rolle og den menneskelige kontrol fremgår af PR'en.

**Alternativer.** Direkte PR'er til `main` kræver færre sammenfletninger, men giver os mindre plads til fælles afprøvning før release. En fast branch pr. person gør ejerskab synligt, men blander let flere opgaver. Vi viser ejerskab via assignee og commits.

**Omkostning.** Flere grene giver flere reviews og risiko for forskelle mellem `dev` og `main`. Den releaseansvarlige kontrollerer forskellene og fører rettelser tilbage. Kortet bliver i In review under ventetiden med link til den integrerede commit.

**Efterprøvning.** Ved første release følger en anden i gruppen et issue fra kriterium til test og commit på `main`. Registrér ventetid efter merge til `dev` og eventuelle glemte rettelser. Hvis reviewkolonnen skjuler frigivelsesstatus, så overvej sammen en separat tavlestatus. Første gennemløb frem til release er stadig åbent.

**Første observation, 7. december.** Ved oprettelsen af #11 var issue og kort i forskellige statusser. Efter oprettelsen af [PR #12](https://github.com/nixhajete09/Eksamen-OKIT/pull/12) blev begge sat til In review og genindlæst med samme resultat. Derfor kontrollerer vi nu projektfeltet særskilt. Ved næste opgave undersøger vi, om dobbeltregistreringen gentager sig.
