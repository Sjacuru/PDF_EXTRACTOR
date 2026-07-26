Status: accepted

# Perfil GPU como ambiente canônico de qualidade

O padrão de qualidade do sistema é definido pelo perfil de hardware com GPU dedicada — referência: NVIDIA RTX 5070 Ti (16 GB GDDR7), Intel Core Ultra 9, 2×64 GB DDR5, SSD NVMe 2 TB (máquina pessoal do desenvolvedor; a aplicação roda integralmente nela — topologia monolítica, ver DAN-0001 para exposição futura como serviço) — permitindo selecionar a classe superior de modelos por categoria de objeto (OCR neural transformer, análise de layout, VLMs locais para descrição contextual de imagens) sem autocensura de custo computacional. Motivo: a premissa central do projeto é fidelidade máxima para consumo por IA, e os documentos-alvo são complexos justamente nos objetos onde modelos leves de CPU são o gargalo de qualidade.

## Consequences

- O perfil CPU (sem CUDA) passa a ser fallback documentado, não o teto: o pipeline deve rodar em CPU com motores alternativos, com qualidade explicitamente inferior.
- Benchmarks e critérios de aceitação de qualidade são medidos no perfil GPU.
- O desenvolvimento pode ocorrer em máquina sem GPU (notebook), mas a validação canônica ocorre no perfil GPU.
