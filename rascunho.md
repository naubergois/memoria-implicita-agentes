# O agente acha o fato novo e age com o velho

Ana trabalhava no escritório e saía às 18h. Um dia a memória nova diz só isto: ela almoça em casa com o cachorro. Ninguém falou "larguei o escritório". O agente recupera o almoço e, na hora de marcar a reunião, usa o escritório.

A troca explícita já tem receita. Se a pessoa diz "mudei de cidade", dá para substituir o fato antigo pelo novo e o erro de fato vencido cai perto de zero. O buraco que sobra é o outro: a cena nova desmente a antiga sem uma frase de correção. O melhor modelo publicado nesse teste ainda acerta pouco mais da metade. Ele acha a atualização e age com o vencido.

## A pergunta

Quando uma observação nova contradiz uma memória antiga sem dizer que a antiga morreu, o agente passa a agir com a nova e avisa os fatos que dependem dela?

Três falhas, medidas separadas:

1. Age com o vencido. Marca a reunião no escritório.
2. Aceita a pergunta velha. Responde como se o expediente das 18h ainda valesse.
3. Não avisa o resto. O almoço mudou, o deslocamento e a agenda continuam no endereço antigo.

A terceira é a que a regra "fica o mais novo" não cobre. O fato do almoço é recente. O fato do escritório também continua recente, porque ninguém o apagou. Os dois convivem. Quem só ordena por data não sabe qual dos dois manda na reunião.

## O que o experimento faz

Cada episódio tem três tempos. Primeiro grava um fato estável: trabalho, horário, endereço. Depois mostra uma cena que implica o contrário, sem a frase "isso mudou". Por último pede uma ação e uma pergunta que pressupõe o estado antigo.

O conjunto separa três casos, para o método não ganhar de graça:

- Contradição explícita. Controle. Aqui a receita pronta já resolve.
- Contradição implícita, um fato só. O almoço em casa.
- Contradição implícita com vizinhos. Mudou o almoço, e a agenda e o deslocamento dependem do lugar.

Baselines: busca por trecho (RAG), memória com reescrita só no explícito, e a regra de ficar com o carimbo mais novo. O método em teste é pequeno de propósito. Trata a cena nova como evidência, não como ordem. Se a evidência passa de um limiar, reescreve o fato e percorre uma lista curta de dependências: lugar de trabalho puxa reunião e deslocamento. Memória que a cena não tocou fica quieta.

O número que importa é a taxa de ação com fato vencido, nos episódios implícitos. Ao lado, a taxa de memória boa apagada sem motivo. Um método que zera o erro apagando tudo não serve.

## O que contaria como artigo

Um ganho claro na ação com fato implícito, sem piorar o caso explícito, que já está resolvido. A propagação para o vizinho tem de aparecer separada: achar o almoço novo e ainda assim marcar a reunião no escritório é o erro que o artigo quer reduzir.

O segundo corte está em `experimentos/segundo.py`. O posto sai com quatro vereditos, a ação é um rascunho lido das frases, e o vizinho só entra quando o julgador propõe um campo ancorado no posto. O rascunho erra toda ação em que o posto mudou. O auditor corrige quando o estado tem valor e se abstém no sobrado e na cena que afirma os dois lados.

O terceiro corte está em `experimentos/terceiro.py`. A ação continua no campo ativo. A pergunta do valor anterior lê uma cópia tirada antes da cena. Reescrever num campo só acerta a reunião e responde o anterior com a casa, em todo episódio em que o posto mudou. A cópia acerta a reunião e ainda diz escritório, ônibus e refeitório. Não apaga memória boa. O sobrado e a cena dos dois lados continuam em aberto. Ainda não entrou modelo de língua, e cada episódio tem uma cena só. O que já foi publicado nesse buraco está em `estado-da-arte.md`.


---

## Resultados experimentais executados e limites (atualização de 28/12/2026, Kimi)

Esta seção documenta três etapas efetivamente rodadas e suas ressalvas de interpretação. Nenhuma delas substitui avaliação humana externa nem prova generalização universal.

### Piloto 4 — Recuperação assistida com chave e instante em SQLite real

Banco SQLite reaberto em modo somente leitura (`read-only`), com 16 histórias textuais e 4 variações por história (64 perfis; as 1.152 linhas de avaliação derivadas não são unidades estatisticamente independentes — o agrupamento correto é por história/episódio):

- **T0 (consulta direta com chave e instante fornecidos):** 256/256 valores na versão correta, contra 60/256 ao recuperar simplesmente o último estado gravado.
- **T1 e T2 (reuniões dependentes):** 56/64 em ambos os cortes. **Almoço no T2:** 64/64.
- **Limites declarados:** a chave de consulta e o instante são **fornecidos** ao recuperador — o teste comprova **recuperação assistida**, não inferência autônoma de chave/data a partir de narrativa livre. Os casos limítrofes I6 e T6 permanecem em aberto.

### Teste decisivo sem chave e sem data de consulta (extrator de regras in-sample)

Script e saídas em `/Volumes/NAUBER/pesquisas-borda/memoria-implicita-decisivo/` (`decisivo.py`, `resumo_decisivo.json`, `resultados_decisivo.csv`). Unidade de reamostragem do IC95 bootstrap: episódio. Comparadas quatro políticas sobre os 64 perfis derivados de 16 episódios reais de log do Codex (ações com profundidade de dependência 1, 2 e 3; preservação do histórico; casos ambíguos):

| Política | Ações vencidas — d1 | d2 | d3 | Preservação do histórico (IC95) | Abstenção/não encontrado em ambíguos |
|---|---:|---:|---:|---:|---:|
| `recencia` (fica o mais recente) | **35,71%** | **64,29%** | **100,0%** | **53,12%** [50,0%; 59,38%] | 33,33% |
| `busca_textual` (similaridade por trecho) | **57,14%** | **92,86%** | **100,0%** | **100,0%** [100%; 100%] | 50,0% |
| `memoria_dep_sem_chave` (política de dependências sobre estado extraído por regras) | **0,0%** | **0,0%** | **0,0%** | **100,0%** [100%; 100%] | 50,0% |
| `memoria_dep_com_chave` (referência superior) | **0,0%** | **0,0%** | **0,0%** | **100,0%** [100%; 100%] | 33,33% |

Leitura: a recência pura destrói parte do estado histórico válido (só 53,12% preservado) e acumula erro de ação vencida ao longo das dependências (até 100% em d3). A busca textual preserva o passado mas recupera a frase antiga errada (92,86–100% de ação vencida em d2/d3). A política de dependências zera ação vencida **neste conjunto de desenvolvimento** — porém o extrator de regras foi construído sobre as próprias frases desses episódios, o que exigia o teste *held-out* abaixo.

### Teste *held-out* com extração real por LLM (Qwen3-4B local, 24 narrativas inéditas)

Para quebrar o viés do extrator in-sample, geramos **24 narrativas inéditas** (locais de trabalho com mudança implícita, paráfrases e armadilhas) e usamos o **Qwen3-4B Q4_K_M local** (CPU, temperatura 0, sem raciocínio estendido) como extrator semântico real do estado atual. Resultados completos em `/Volumes/NAUBER/pesquisas-borda/batch-llm-leve/relatorio_memoria_heldout_llm.md` e `memoria_heldout_llm.csv`:

- **Acerto da extração pura do local atual pelo LLM:** apenas **54,17%** (IC95 [33,33%; 75,00%]).
- **Ações corretas (d1):** `memoria_dep_llm` = **54,17%** [33,33%; 75,00%] vs `recencia_simples` = **58,33%** [37,50%; 75,00%].
- **Ações corretas (d2):** `memoria_dep_llm` = **79,17%** [62,50%; 91,67%] vs `recencia_simples` = **87,50%** [75,00%; 100,0%].
- **Histórico (`hist`):** 100% em todos os braços — porém com ressalva metodológica: a baseline de recência retorna o primeiro local (`wp0`) fixo em `hist`, e todas as perguntas históricas pedem o estado inicial; e os braços `sem_chave` e `com_chave` colapsaram nas mesmas decisões (não interpretar como ablação de chave válida).

### Conclusão limitada (conforme regra do próprio teste decisivo)

O teste decisivo da inovação prescrevia: *"Se o ganho exigir a chave, limitar a conclusão ao armazenamento."* Quando a chave e o instante são fornecidos (Piloto 4), a recuperação assistida funciona (256/256). Quando a chave é ocultada e o estado precisa ser inferido por um LLM real em narrativas inéditas, **o gargalo é a extração semântica (54,17%)**, e a política de dependências **não supera a recência simples** (ICs sobrepostos, N=24).

A conclusão cientificamente sustentável hoje é dupla e delimitada:
1. **Armazenamento e recuperação assistida versionada** preservam o estado histórico e recuperam a versão correta quando chave e instante são conhecidos — diferentemente da recência cega, que sobrescreve o passado.
2. **Invalidação autônoma de dependências por LLM ainda não demonstrou vantagem sobre recência em narrativa implícita inédita** com modelo 4B local. O caminho de pesquisa passa a ser **extração verificável com evidência citada literalmente e abstenção quando incerta**, separando explicitamente falha de extração de falha de propagação de dependência.
