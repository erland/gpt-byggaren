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
