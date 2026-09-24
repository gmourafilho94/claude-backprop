# docs/ — o segundo cérebro do claude-orchestrator

| Categoria | Pergunta que responde |
|---|---|
| [`framework/`](framework/) | O que é o framework e como funciona hoje? A referência completa — princípios, anatomia, agentes, hooks, o loop da mudança, multi-repo, instalação, frota, medição, lacunas |
| [`desenho/`](desenho/) | Por que o framework é assim? Decisões numeradas: contexto, decisão, consequências, alternativas, **como verificar** |
| [`acompanhamento/`](acompanhamento/) | Está funcionando? Só o observável, por caso real |

Origem do framework: `gateway_unifast/GUIA-IMPLEMENTACAO.md`. Auditoria da frota (2026-08-19):
<https://claude.ai/code/artifact/aab3e3ca-ee03-43ed-a43e-e071d01e25a1>. O Livro de Treino (o loop, como
usar, o que os loops mediram, os gaps, a cascata desenhada — 2026-08-27):
<https://claude.ai/code/artifact/981c3bfb-3770-4be7-8497-54ac79e8d265>. A versão agnóstica para debate
com colegas — os gaps na definição dos pesos e a interferência da LLM no próprio treino:
<https://claude.ai/code/artifact/0102bc35-91bd-4cb3-945d-14aaae100b18>.

Versão em página, para leitura (2026-09-24):
<https://claude.ai/artifact/Y5oYzL8gHRRgEHYAQQezXQ>.

Se você gastou mais de duas ferramentas descobrindo algo sobre o framework, isso vira doc aqui.

Stage da V1 do FastHub (2026-09-01): checklist do runbook de e-mail
<https://claude.ai/code/artifact/65ee856d-2a30-4506-b2e3-39de6f92680d> e o QA da V1 (funcionalidades + roteiro)
<https://claude.ai/code/artifact/0396f1ba-0804-48fd-99ab-7708f8d4f782>, e o passo a passo da subida
<https://claude.ai/code/artifact/d2f3c5a2-c0b0-4e89-a4a4-e2bfc558eeda>.
