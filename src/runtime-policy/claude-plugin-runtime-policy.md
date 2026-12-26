# Claude Plugin runtime-policy

Kompilera ett separat Skills-first-plugin från samma kanoniska instruktioner,
kontrakt och resurser som övriga runtime-mål. Använd Claude-manifestet i
`.claude-plugin/plugin.json`, utan OpenAI-schema eller marketplace.
Generera inte MCP, hooks eller agenter i v1. Lägg till versionsidentitet i
Skill-frontmatter. Exekvera bara originalscript när värden ger tillgång till
filer, behörigheter och beroenden i ett separat skrivbart workspace.
Dokumentera faktiska hinder och följ deklarerad fallback; anta aldrig
runtimeparitet eller installation enbart från ett godkänt distributionsbygge.


För projekt med flera kanoniska Skills genererar byggmotorn en Claude Plugin-
specifik `start`-Skill som väljer relevant Skill utifrån användarens avsikt.
Skapa ingen extra kanonisk Skill enbart för routning. Bevara ett befintligt
kanoniskt `start` och generera ingen router för projekt med en enda Skill.
Dokumentera `/<project-id>:start` och direktanrop; om värden inte kan aktivera
vald Skill, hänvisa till dess direkta kommando utan att simulera aktivering.
