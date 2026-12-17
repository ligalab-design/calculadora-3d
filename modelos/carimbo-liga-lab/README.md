# Carimbo Personalizado LIGA LAB — multipartes

Modelado no **Blender 4.0** (`carimbo_liga_lab.blend`), gerado por `blender/build_stamp.py`:
`blender -b -P blender/build_stamp.py -- --render`. As medidas ficam no topo do script.

## Medidas
- Base: 150 × 90 mm, que também é a área de impressão.
- Altura da base: 50 mm. Altura total: 95 mm.
- Desenho da matriz: monograma de 55 × 52 mm e "LIGA LAB." com 132 × 17 mm. Relevo de 2,0 mm.

## Peças e montagem (de cima para baixo)
| # | Arquivo | Material / cor | Como encaixa |
|---|---|---|---|
| 1 | `1_pegador.stl` | PLA/PETG rosa | Encaixa no pino em "D" do corpo, que não deixa girar. Tem 3 nervuras de pressão. Uma gota de cola é opcional. |
| 2 | `2_corpo.stl` + `2_corpo_logo_relevo.stl` | Creme + rosa | O logo da frente é uma peça separada, para multicor. |
| 3 | `3_placa_fixacao.stl` | PLA/PETG creme | Ligada ao corpo por 4 pinos-guia. Embaixo tem um rebaixo com aba de retenção. |
| 4 | `4_matriz_TPU.stl` | TPU rosa (95A) | **Encaixe por pressão no rebaixo da placa.** O degrau do dorso trava acima da aba de 0,6 mm. Para trocar, puxe pelos entalhes das pontas. |
| 5 | `5_pino_guia_x4.stl` | PLA | Imprima 4. Ficam justos no corpo (furo de 6,1, pode colar) e removíveis na placa (furo de 6,3). |

**Multicor no Bambu Studio:** selecione `2_corpo.stl` e `2_corpo_logo_relevo.stl` e arraste os dois juntos. Quando perguntar, responda **Sim** para carregar como um único objeto com várias peças.

## Impressão (Bambu Lab P2S)
- Os STL já estão na orientação de impressão. A placa e a matriz foram exportadas viradas.
- Nenhuma peça precisa de suporte.
- **Corpo:** 3–4 paredes, preenchimento gyroid de 10–15 %. É a peça maior.
- **Pegador:** 4 paredes, preenchimento de 20 %.
- **Placa:** imprima com o rebaixo para cima.
- **Matriz em TPU:** imprima com o desenho para cima. Use 100 % de preenchimento, ou 3 paredes e 40 %. Velocidade baixa.
