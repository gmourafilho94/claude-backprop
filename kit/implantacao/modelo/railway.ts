// O arquivo de infra deste repositório no Railway (desenho 0010 do claude-orchestrator).
// Escrito à mão, só com os serviços do lock-in do `docs/artifacts/implantacao.yml`.
// Nunca `railway config migrate --apply`: ele gera o projeto inteiro e limpa o Config File no painel.
import { defineRailway, github, project, service } from "railway/iac";

// O recorte deste repositório no projeto. O mesmo nome de `iac.recorte` no artefato.
// Sem esta linha o plano é do projeto inteiro, e o apply apaga todo recurso que não está aqui.
export const partial = "<nome-do-repositorio>";

export default defineRailway(() => {
  // O nome é o `railway.nome` do serviço no artefato. Os valores abaixo são os que o `railway.json`
  // declarava: builder, Dockerfile, start, healthcheck e a política de restart.
  const api = service("<railway.nome da api>", {
    source: github("<org>/<repositorio>", { branch: "stage", checkSuites: false, rootDirectory: "/apps/api" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "Dockerfile", watchPatterns: ["/apps/api/**"] },
    start: "<startCommand do railway.json, se houver>",
    healthcheck: "/api/saude",
    healthcheckTimeout: 30,
    deploy: { restartPolicyType: "ON_FAILURE", restartPolicyMaxRetries: 5 },
  });
  const web = service("<railway.nome da web>", {
    source: github("<org>/<repositorio>", { branch: "stage", checkSuites: false, rootDirectory: "/apps/web" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "Dockerfile", watchPatterns: ["/apps/web/**"] },
    healthcheck: "/",
    healthcheckTimeout: 30,
    deploy: { restartPolicyType: "ON_FAILURE", restartPolicyMaxRetries: 5 },
  });

  // O nome do projeto é o do painel. `managed: false`: as variáveis seguem pelos verbos do adaptador
  // (`definir`, `referenciar`, `gerar-segredo`), e o arquivo não as lê nem escreve.
  // O banco fica fora do arquivo: sem dono, ninguém o toca.
  return project("<nome do projeto no Railway>", {
    variables: { managed: false },
    resources: [api, web],
  });
});
