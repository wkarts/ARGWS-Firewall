# ARGWS Firewall — recursos nativos e proxy opcional

A imagem candidata preserva PF/NAT, PPPoE, VLAN, bridge, VPN, Unbound, Suricata,
Traffic Shaper e NetFlow/Insight. O recurso só captura o tráfego que passa pelo
firewall; placas virtuais na mesma bridge não isolam dois segmentos físicos.
O menu Serviços contempla recursos nativos; nomes podem variar com o idioma.

| Recurso | Menu nativo | Estado inicial |
| --- | --- | --- |
| Permitir/bloquear domínios | Services → Unbound DNS → Blocklists | Resolver disponível; listas configuráveis |
| DNS interno/upstream | Services → Unbound DNS → Query Forwarding | Sem apontar para IP da empresa; configurar manualmente e evitar loops |
| Redirecionar DNS | Firewall → NAT → Port Forward | Nenhuma regra automática |
| IP, rede, porta, horário | Firewall → Rules / Aliases / Schedules | Políticas de fábrica preservadas |
| Redirecionamento de portas | Firewall → NAT → Port Forward | Nenhum redirecionamento empresarial |
| Masquerade | Firewall → NAT → Outbound | Padrão nativo |
| QoS e VoIP | Firewall → Shaper | Nenhum limite de banda automático |
| Multi-WAN | System → Gateways → Group | Nenhum gateway empresarial fixado |
| IDS/IPS | Services → Intrusion Detection | Desligado até homologação; começar IDS |
| NetFlow | Reporting → NetFlow / Insight | Coleta local quando habilitada; nenhum exportador remoto |
| DHCP/RA | Services → Dnsmasq DNS & DHCP | Desligado na ISO |
| Proxy | Services → Web Proxy (Squid) | Instalado na variante com Squid, modelo desligado; nenhuma regra de interceptação |

## DNS sem proxy
Configure os clientes para usar o resolver da LAN e crie políticas por sub-rede
no Unbound. No firewall, permita DNS somente ao resolver autorizado, se isso
for adequado à topologia; não altere rotas/NAT de produção sem teste. DNSBL
impede resolução de domínios e subdomínios, não filtra o caminho de uma URL HTTPS.
DoH/DoT, VPNs, IPs diretos e ECH podem limitar a visibilidade.

## Squid opcional
A remasterização padrão tenta instalar `os-squid` e sua dependência `squid` na
raiz descartável, exclusivamente pelo repositório assinado da base. O build
recusa plano que atualize/remova pacotes existentes e verifica inventário antes e
depois. No modo padrão AUTO, se a integração falhar, toda a raiz de staging é
descartada e extraída novamente da mídia autenticada antes de gerar a ISO sem
Squid. A falha e o estado real são anexados ao candidato. O modo required exige
Squid e falha se indisponível; omit não tenta instalar o proxy.
O proxy não é requisito do PF, DNS, NAT ou inspeção Suricata. Não existe CA de
interceptação compartilhada na ISO. Crie CA única por instalação apenas quando
houver autorização e necessidade; instale confiança somente nos clientes
administrados. Preserve exceções para bancos, SEFAZ, mTLS e certificados digitais.
Sem inspeção HTTPS, não é possível prometer filtro de URL/corpo criptografado.

## Homologação
Instalar em VM isolada, sem NIC de produção, validar boot/instalação e versão;
testar DHCP/RA desativados (`sockstat -46l -p 67,547` e captura de RA), verificar
proxy sem listener (`sockstat -46l -p 3128,3129`) e depois criar rede de teste para
DNS allow/block, port forward, PPPoE, VPN, QoS, IDS e NetFlow local.
Verificar destinos de tráfego por captura independente, não só grep.
Somente depois aprovar a integração ao ambiente real.
