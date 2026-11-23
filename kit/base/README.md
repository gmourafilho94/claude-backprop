# kit/base — o framework genérico

O mecanismo do desenho 0001 que todo repositório da frota tem: a ficha (`docs/mudancas/TEMPLATE.md`),
`/expectativa` e `/confrontar`, o hook de escopo (também no Bash), o `confrontar.py` e os guardrails
de base (guard, segredos, fronteira, docs pt-BR, inbox, camadas, artefato, teste relacionado).
`MANIFESTO.md` diz de onde veio cada arquivo e o que ficou para decidir; `framework.json` é a versão.

`claude/` vai para `.claude/` e `docs/` vai para `docs/` do repositório alvo. Esta pasta não se chama
`.claude/` para que nada aqui seja lido como configuração deste repositório.

## Instalar ou atualizar num repositório

Numa sessão **no** repositório alvo, nunca daqui (regra 4; `.claude/**` do alvo só por sessão interativa):

1. Compare cada arquivo de `framework.json` com o do repositório. O que for igual não muda. Quando o
   do repositório tiver regra de domínio, ela continua lá, e o mecanismo novo entra por cima.
2. `claude/hooks/config.json`, `claude/settings.json` e o `case` de caminhos do `auto-test-runner.sh`
   são **modelos**: preencha os `AJUSTE` com o domínio do repositório.
3. Cole as tasks de `modelo/Taskfile.framework.yml` no `Taskfile.yml`.
4. Os hooks de `kit/implantacao/` (guard com a porta de implantação, `check-implantacao`), quando o
   repositório tiver deploy, substituem os daqui.
5. Pronto quando `task hooks:test` passa verde no repositório e o commit lá registra
   `kit/base 0.1.0`.

Aqui, `task kit:test` roda as suítes da base contra estes arquivos.
