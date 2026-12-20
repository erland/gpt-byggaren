# Claude Plugin runtime-policy

Kompilera ett separat Skills-first-plugin från samma kanoniska instruktioner,
kontrakt och resurser som övriga runtime-mål. Använd Claude-manifestet i
`.claude-plugin/plugin.json`, utan OpenAI-schema eller marketplace.
Generera inte MCP, hooks eller agenter i v1. Lägg till versionsidentitet i
Skill-frontmatter. Exekvera bara originalscript när värden ger tillgång till
filer, behörigheter och beroenden i ett separat skrivbart workspace.
Dokumentera faktiska hinder och följ deklarerad fallback; anta aldrig
runtimeparitet eller installation enbart från ett godkänt distributionsbygge.
