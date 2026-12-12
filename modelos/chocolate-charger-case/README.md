# Chocolate Bar Charger Case (LIGA LAB) — Xiaomi 67W

Modelado no **Blender 4.0** (`chocolate_charger_case.blend`). Gerado pelo script `blender/build_case.py`:
`blender -b -P blender/build_case.py -- --render`. Altere as medidas no topo do script e rode de novo.

## Peças
| Arquivo | O que é |
|---|---|
| `corpo.stl` | Corpo: 9 gomos, monograma LG rebaixado em cada um, encaixe do carregador, traseira lisa com LG + LIGA LAB. |
| `tampa.stl` | Tampa inferior: 3 gomos e lingueta com travas laterais por pressão. |
| `corpo_LG_inlay.stl` | Preenchimento dos LG (e da traseira) do corpo. Só para impressão multicor. |
| `tampa_LG_inlay.stl` | Preenchimento dos LG da tampa. Só para impressão multicor. |

**1 cor:** imprima só `corpo.stl` e `tampa.stl`. O LG fica gravado com 1,0 mm de profundidade no topo de cada gomo.
**Multicor (AMS, Bambu Studio):** selecione `corpo.stl` + `corpo_LG_inlay.stl` e arraste juntos. Quando perguntar, responda **Sim** para carregar como um único objeto com várias peças. Depois atribua outra cor ao inlay. Faça o mesmo com a tampa.

## Medidas (mm)
- Externo: 55,5 × 34,0 (com os gomos) × 92,0. Cantos frontais R6 e arestas R2.
- Cavidade: 49,8 × 28,4, para o carregador de 49,3 × 28,0 × 54,7. Altura útil de 55,0.
- 4 nervuras de pressão seguram o carregador, com interferência de 0,1.
- Fenda dos pinos: 30 × 11. Parede superior: 2,0.
- Espaço do cabo, sob o carregador até o fundo da tampa: ≈ 32 (cabo de 1,0 a 1,2 m).
- Emenda tampa/corpo: z = 24,1, escondida no sulco entre as fileiras.
- Lingueta da tampa: 7 de altura, folga de 0,2 por lado, 2 abas flexíveis com ressalto de 0,45 que travam em canais no corpo.
- Gomos: 15,3 × 19,9 na base, 2,6 de altura, laterais inclinadas (forma) e topo arredondado. Monograma com 9,6 mm de largura e 1,0 de profundidade.

## Impressão (Bambu Lab P2S)
PETG (recomendado) ou PLA. Camada de 0,20 mm, 3–4 paredes, preenchimento de 15–20 %, sem suportes.
- Corpo: de cabeça para baixo (topo na mesa).
- Tampa: fundo na mesa.

Fonte da traseira: Montserrat SemiBold (licença OFL, `blender/OFL.txt`).
