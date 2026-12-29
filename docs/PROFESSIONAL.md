# Escopo Professional

Uma edição, sem limitações artificiais próprias. As funções que já fazem parte da Community
não são retiradas nem bloqueadas pelo Transformer. Não há licenciamento comercial de terceiro
sendo burlado. Funcionalidades adicionais devem ser desenvolvidas ou integradas a partir de
projetos abertos licenciados, com testes independentes de segurança e compatibilidade.

| Capacidade | Estado desta PR |
| --- | --- |
| PF, NAT, multi-WAN, VLAN, bridge, PPPoE, VPN, DNS/DHCP, captive portal, IDS/IPS | Base Community preservada; homologação em VM pendente |
| Identidade ARGWS e verificação de integridade | Implementadas em perfis |
| Privacidade e exclusão do código de upload auditado | Implementadas para alvos conhecidos; auditoria real pendente |
| ISO remasterizada | Pipeline implementada; execução e homologação pendentes |
| WAF e DNS autoritativo integrados | Backlog de integração aberta; não entregues |
| Gestão centralizada / backup central / monitoramento | Backlog de desenvolvimento próprio; não entregues |
| ARGWS Licencys | Contrato/autenticação/consentimento/endpoint pendentes; nenhuma conexão ativa |
| Assinatura de releases e política de atualização própria | Backlog; manter atualizações upstream autenticadas |

Nunca ativar automaticamente interfaces, regras, plugins, exportadores ou mudanças de topologia.
Cada módulo adicional precisa ter licença revisada, dependências fixadas, documentação,
serviços isolados, rollback, auditoria e testes de rede.
