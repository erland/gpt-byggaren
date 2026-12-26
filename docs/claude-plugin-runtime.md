# Claude Plugin-runtime

Claude Plugin är en separat Skills-baserad distribution. GPT Byggarens egen
konfiguration bygger `<project-id>-claude-plugin-<version>.zip` som ett
likvärdigt runtime-mål. Äldre femmålsprojekt fortsätter fungera. Nya projekt
deklarerar alla sex mål som standard med `build_system.runtime_target_contract: 2`.
Kanonisk installerare och leveransvalidering stöder `--require-current-targets`
för att avvisa en ny femmålsprofil även om kontraktsmarkören saknas.
Äldre omarkerade femmålsprojekt kan fortsatt installera motorn; en explicit
säker kopieringsmigrering med `--upgrade-build` uppgraderar en komplett
femmålsprofil till sex mål. Ofullständiga eller avvikande profiler kräver granskning.

ZIP-roten innehåller `.claude-plugin/plugin.json`, `skills/<id>/SKILL.md`
med kanoniska resurser, `README.md`, `VERSION`, `MANIFEST.json` och
`runtime-contract.json`. Marketplace, hooks, agenter och MCP ingår inte i v1.

- Personligt plugin: ladda upp ZIP-filen i Claudes plugin-gränssnitt där
  funktionen är tillgänglig.
- Claude Code: `claude --plugin-dir <path>` laddar en lokal ZIP/katalog för
  sessionen. `claude plugin validate <uppackad-katalog>` kan verifiera manifestet.
- Chat, Cowork och Code skiljer sig i faktisk åtkomst till resurser och exekvering.
  Föredra originalscript och ett separat skrivbart projektworkspace.
- GPT Byggaren inkluderar originalmotorn i distribution-and-parity Skill.
  Kör dess ordinarie self-test före installerare eller byggare.
- Ett deklarerat projektspecifikt Engine-arkiv levereras separat även vid
  Claude Plugin-bygge, om det är aktiverat.

Python-valideringen kontrollerar staging och motsvarande leverans-ZIP.
Den intygar inte att pluginet har installerats eller körts i Claude.
Officiellt format: https://code.claude.com/docs/en/plugins/manifest-reference


## Gemensam ingång för flera Skills

Byggmotorn genererar `skills/start/SKILL.md` endast i Claude Plugin när
projektet har minst två kanoniska Skills och ingen redan heter `start`.
Anropa exempelvis `/gpt-byggaren:start Skapa en GPT för dokumentanalys`.
Det genererade start-skillet väljer utifrån uppgiften, konversationen och
Skill-beskrivningarna, aktiverar vald Skill med dess kvalificerade namn
och bevarar uppgiftens kontext. Vid verklig oklarhet frågar det användaren.
Om värden inte kan aktivera en annan Skill hänvisar det till det exakta
direkta kommandot. Ingen automatisk exekvering eller hostgaranti utlovas.

Routern är avsedd för explicit användaranrop, innehåller inga egna
verksamhetsinstruktioner eller script och listas i pakets README, manifest
och runtime-contract. Direktanrop fortsätter fungera. Ett kanoniskt
`start` bevaras oförändrat som projektets egen ingång; projekt med endast
en Skill får ingen extra router. Inga andra distributionsmål ändras.
Det krävs ingen ny kanonisk deklaration, schemaändring eller migrering:
nya och befintliga projekt får funktionen vid ombyggnad med den nya motorn.
Staging- och ZIP-validering verifierar den genererade ingången; faktisk
Skill-aktivering i Claude Chat, Cowork och Code måste verifieras i värden.
