# Glossário

| Termo | Em uma linha |
|---|---|
| **Adaptador** | `.claude/implantacao/adaptador.py`: a porta única da implantação (`task implantacao:*`), com a política antes de toda chamada ao provedor |
| **ADR** | Decisão de arquitetura numerada em `docs/adr/`, escrita pelo `tech-lead`. Decisão aceita não se edita; muda por ADR nova |
| **Agente** | Persona em `.claude/agents/` com modelo, ferramentas e fronteira do que edita |
| **Artefato** | O contrato de máquina em `docs/artifacts/*.yml` (`api.yml`, `schema.yml`, `queue.yml`, `env.yml`, `web.yml`); o sha256 dele trava o inbox |
| **Artefato de implantação** | `docs/artifacts/implantacao.yml`: provedor, serviços, ambientes, autonomia, credencial e lock-in |
| **Autonomia** | O que o agente pode no provedor, por ambiente: `nenhuma`, `observar`, `operar`, `provisionar` |
| **Aviso** | Impacto informado a outro repositório sem pedir entrega (`docs/avisos/`, `impact-notifier`) |
| **Cascata** | Propagar um contrato e disparar `claude -p` em cada follower com inbox pendente; hoje à mão |
| **Causa** | A origem de um ✗ do confronto: `E` expectativa, `I` implementação, `R` regra ausente, `D` decisão não tomada, `?` não sei |
| **Como corrigir** | O fecho obrigatório de toda mensagem de bloqueio de hook |
| **Comando** | Fluxo em `.claude/commands/`, invocado por `/nome`; só coordena |
| **Confronto** | A seção `## Confronto` da ficha: o diff julgado contra a expectativa, com veredito e causa por item |
| **CONFORME / DIVERGE** | Os dois vereditos do confronto. DIVERGE vem com lista numerada e causa |
| **Contrato** | O acordo entre repositórios em `docs/contracts/` do núcleo, com fases, lados e donos |
| **Escape** | Comentário `*-exempt: <motivo>` que isenta uma linha de um hook de conteúdo |
| **Expectativa** | Ficha + testes vermelhos commitados antes do código |
| **Ficha** | `docs/mudancas/M-NNNN-*.md`: a unidade do loop da mudança |
| **Follower** | Repositório que consome o artefato do núcleo e recebe inbox |
| **Frota** | Os repositórios de `~/repositories` sob o framework |
| **Hook** | Script em `.claude/hooks/` ligado a um evento; `exit 2` bloqueia |
| **Inbox** | `docs/inbox/<slug>.md` no follower: o contrato que chegou, com `estado:` e o sha dos artefatos |
| **Inbox reverso** | Proposta do follower ao núcleo, `estado: aguardando-veredito` |
| **Kit** | O instalador em `fast_hub_front/claude-framework/` |
| **Lock-in** | Os serviços do projeto do provedor que pertencem ao repositório, fixados por id no artefato (0005) |
| **Loop** | Uma sessão, num repositório, para uma fase. ≠ tarefa |
| **Loop principal** | A conversa com o humano, em oposição a um subagente; dona do meta-trabalho em `.claude/**` |
| **Manutenção** | A sessão que lê os confrontos, confirma causas e só ajusta o framework onde a causa se repete |
| **Núcleo** | Repositório dono de ADRs, contratos e artefatos (no FastHub, o `gateway_unifast`) |
| **Preset** | Bloco `fronteira` pronto para o `config.json` (`nuxt-bff`, `next-bff`, `nenhuma`) |
| **Rodada** | Uma captura do coletor em `docs/acompanhamento/rodadas.csv` |
| **Skill** | Conhecimento reusável em `.claude/skills/`, sem persona |
| **Stack** | Repositório que propaga, dispara e coleta e não possui nada (`fasthub-stack`) |
| **Tarefa** | O contrato inteiro (N fases × M lados); termina quando todos os lados estão `entregue` |
| **Taskfile** | `Taskfile.yml`, a porta única de comandos |
