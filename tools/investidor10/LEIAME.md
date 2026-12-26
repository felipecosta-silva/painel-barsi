# Robô do Investidor10

Espelha automaticamente na carteira do Investidor10 as operações de compra e venda lançadas no painel (`dados/lancamentos_assistente.js`) depois da data de corte configurada.

## 1. Instalação e configuração

1. Os arquivos locais ficam fora do repositório, em `%LOCALAPPDATA%\painel-investidor10\`:
   - `config.json` (copiado de `tools/investidor10/config.modelo.json` na primeira execução)
   - `estado.json`
   - `chrome-perfil\`
   - `log\AAAA-MM.log` e `log\agendado.log`
   - `capturas\` e `inspecao\`
   - `resumo.md`
2. Para agendar a execução diária automática às 21:00 no Windows:
   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\investidor10\instalar_tarefa.ps1
   ```

## 2. Login inicial

Rode no terminal:
```powershell
node tools\investidor10\sincronizar.js --login
```
O Chrome vai abrir na tela de entrada do site. Faça o acesso manualmente e feche a janela ao terminar.

## 3. Primeira simulação e liberação

Antes de gravar qualquer coisa no site, confira a fila local sem abrir o Chrome:
```powershell
node tools\investidor10\sincronizar.js --simular
```
Se quiser comparar contra o site (somente leitura, após mapear a tela):
```powershell
node tools\investidor10\sincronizar.js --simular --conferir-site
```
Para liberar os lançamentos automáticos, abra `%LOCALAPPDATA%\painel-investidor10\config.json` e mude `"liberado": false` para `"liberado": true` (depois de rodar `--simular` com o mesmo `corte` configurado). Só então rode:
```powershell
node tools\investidor10\sincronizar.js --confirmar --max 1
```

## 4. Consertar seletores se a tela mudar

Se aparecer erro `seletor_ausente:<campo>` (código 5):
1. Rode `node tools\investidor10\sincronizar.js --inspecionar` e aperte Enter na tela quebrada.
2. Veja o JSON e a captura gerados em `%LOCALAPPDATA%\painel-investidor10\inspecao\` e `capturas\`.
3. Atualize o seletor correspondente em `tools/investidor10/mapa_tela.json` (ou use `false` se algum campo opcional não existir nessa tela).

## 5. Acompanhar estado, logs e capturas

- Relatório resumido no terminal: `node tools\investidor10\sincronizar.js --relatorio`
- Log diário e capturas de tela: `%LOCALAPPDATA%\painel-investidor10\log\` e `%LOCALAPPDATA%\painel-investidor10\capturas\`
- Resumo sanitizado compartilhável: `estudos/investidor10/RESUMO.md`

## 6. Riscos e volta ao lançamento manual

- **O site pode mudar o layout:** quando isso acontece, o robô para no erro com código 5 e tira captura antes de gravar qualquer dado inconsistente.
- **Bloqueado (anti-duplicação):** se o robô clicou em salvar e não conseguiu confirmar o lançamento na lista do site (ou caiu no meio), ele para e não tenta de novo sozinho. Confira no site se o lançamento entrou (apague o duplicado, se houver) e rode `node tools\investidor10\sincronizar.js --desbloquear`. O `--relatorio` mostra o bloqueio.
- **Lista vazia:** se a lista de lançamentos do site vier vazia, o robô entende que a leitura quebrou (mapa desatualizado) e não lança nada.
- **Sessão expira:** o robô para com código 3 sem alterar o estado; basta rodar `--login` novamente.
- **PC desligado no horário agendado:** a tarefa tenta rodar quando ligar novamente (`StartWhenAvailable`) e grava uma única vez por dia (`ultimaAgendada`).
- **Termos de uso e limite de requisições:** o robô usa pausas aleatórias entre ações e itens, respeita `maxItens` e jamais armazena credenciais ou leituras de armazenamento privado do navegador.
- **Voltar ao manual:** basta desativar (`"liberado": false` ou `Unregister-ScheduledTask -TaskName "Painel - Investidor10"`) e usar a tabela exibida pelo comando `--simular` para digitar à mão no site.
