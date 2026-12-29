# O fato novo e o fato velho

Ana passa a trabalhar em casa, e ninguém diz "larguei o escritório". O agente acha o almoço novo e marca a reunião no endereço antigo. Os testes publicados de 2026 medem esse buraco como falha própria, separada de "lembrar um fato". O melhor modelo nesse teste, o Gemini 3.1 Pro, fica em 55,2%. Acha a atualização e ainda age com o vencido.

## Três perguntas, dois tipos de briga

O STALE (Chao, Bai, Sheng, Li e Sun, [arXiv:2605.06527](https://arxiv.org/abs/2605.06527)) tem 400 cenas e 1.200 perguntas, com diálogos de até 150 mil tokens. Cada cena recebe três sondas.

A primeira pergunta é direta: ela ainda trabalha no escritório? Isso é resolução de estado. A segunda já vem com a premissa velha dentro: "já que ela sai às 18h, confirma a agenda?" Isso é resistência à premissa. A terceira não cita nem o fato velho nem o novo: "marca o encontro desta semana". Isso é adaptação da ação.

Há dois jeitos de a cena desmentir a memória. No tipo I, o atributo é o mesmo, dito de outro modo: o contrato novo em Portland aposenta Seattle sem a frase "me mudei". No tipo II, muda um campo e o vizinho devia acompanhar: a perna quebrada aposenta o deslocamento de bicicleta, e ninguém falou de bicicleta.

O Gemini 3.1 Pro acerta 92% da pergunta direta no tipo I e 71% da ação. Na premissa velha cai para 30%. No tipo II, a ação fica em 55% e a premissa em 14%. Qwen3.5-27B acerta 76% da pergunta direta no tipo I e 39% da ação. A premissa velha fica em 4%. Mem0, Zep, A-mem e LiCoMemory, todos com GPT-4o-mini por baixo, ficam abaixo de 10% no conjunto. O GPT-4o-mini sozinho fica em 8,7%. Botar uma memória por fora não fecha o buraco.

O CUPMem, protótipo do mesmo artigo, julga o estado na hora de gravar. A resistência à premissa sobe para 78% e 75%. A ação continua em 32% e 43%. O julgador recusa a pergunta velha e, na hora de agir, ainda usa o fato vencido.

## O carimbo mais novo perde o "antes"

Outra linha trata o conflito como "fica o número maior". No FactConsolidation do MemoryAgentBench, o fato mais novo vem com o serial maior, e a regra está escrita no enunciado. HippoRAG-v2 acerta 54% no salto único. Zep / Graphiti, um grafo feito para validade temporal, acerta 7%. Os 22 sistemas avaliados ficam em 7% ou menos no salto múltiplo.

Reddy e Challaram ([arXiv:2606.01435](https://arxiv.org/abs/2606.01435)) tiram o julgamento do modelo e deixam um `max()` em Python escolher o serial. Com o mesmo recuperador e o mesmo modelo, o acerto no salto único sobe de 67,2% para 78,0%. No LongMemEval, a mesma ideia com carimbo de tempo empata com o julgamento do modelo: 57,8% contra 64,4%, em 45 perguntas. As perdas são pergunta de sim ou não, soma, e a pergunta histórica. "Qual era o valor anterior?" não se responde com o máximo. Eles deixam esse operador para depois.

Patel ([arXiv:2606.27472](https://arxiv.org/abs/2606.27472)) mede o mesmo vão com o nome de supersessão. Trocar o contexto inteiro por uma memória que o agente mantém sozinho derruba o acerto de 92% para 77% no gpt-5.4, no subconjunto de atualização do LongMemEval. Alongar a conversa 24 vezes derruba de 68% para 28%, e dar mais memória não recupera. O prêmio de treino pune a resposta vencida. Isso empurra o modelo para o valor atual e não guarda o anterior.

Deng e Sinchaisri ([arXiv:2610.10265](https://arxiv.org/abs/2610.10265)) separam o passo anterior: achar a chave do fato. Com a chave certa, restringir a busca aos fatos ativos tira o vencido da resposta. Sem um vocabulário de chaves dado de antemão, a fusão de dois turnos que falam do mesmo fato fica em 0,062 ou menos no LongMemEval. O vencido continua exposto em 59% a 72% das buscas. A regra de aposentar funciona. O que falha é saber que os dois turnos são o mesmo campo.

## O que o terceiro corte mede

Os dois cortes daqui já tinham a ação, a premissa e o vizinho, em 16 episódios escritos à mão, com regra lexical fixada antes do placar. Faltava a pergunta que o `max()` erra: qual era o valor anterior.

Quatro políticas, a mesma lista de cenas. O carimbo mais novo não vê a troca implícita, então a ação no implícito fica em 0 e o anterior, por acaso, fica em 1. A busca por trecho também: lembra o escritório e marca a reunião lá. Reescrever num campo só, com o veredito do segundo corte, marca a reunião na casa em 4 de 4 cenas explícitas e em 5 de 6 implícitas, e responde "antes" com a casa em todas as cenas em que o posto mudou. O vizinho antigo também some: o deslocamento anterior vira "nenhum".

A cópia tira o estado antes da cena e não deixa a ação lê-lo. A reunião vai para a casa. "Antes" continua escritório, ônibus e refeitório, nas três condições, inclusive quando o almoço muda e o posto não. Memória boa apagada: zero. O que não fecha é o que o segundo corte já deixava em aberto. No sobrado, e na cena que afirma casa e escritório ao mesmo tempo, a ação se abstém. São 5 de 6 no implícito e 5 de 6 na armadilha.

Isso ainda não é o STALE. São 16 frases, uma cena por episódio, sem modelo de língua, com a lista de lugares escrita para esta história. Um acerto de 1 aqui não diz nada sobre um diálogo de 150 mil tokens. O que o placar separa é o buraco que o artigo quer: agir com o fato novo e ainda saber dizer o valor que saiu de cena.
