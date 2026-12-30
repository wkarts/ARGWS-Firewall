# Atualizações ARGWS pelo GitHub

A partir de 0.3.2-dev, o cliente `scripts/argws-update.py` pode consultar e baixar
**um Transformer candidato** pelo repositório público wkarts/ARGWS-Firewall.
Nenhum identificador de instalação, diagnóstico, lista de sites ou credencial é
transmitido. O GitHub/CDN naturalmente recebe os dados de transporte (IP,
horário e User-Agent). Não existe timer nem atualização automática.

O cliente exige tag explícita, versão instalada, versão base e chave pública
ARGWS obtida por canal independente. Verifica assinatura RSA/ECDSA-SHA256 via
OpenSSL, expiração, versão crescente, compatibilidade e tamanho/hash do pacote.
Recusa redirecionamentos fora do GitHub e CDN de releases, não extrai nem
executa conteúdo. Instalação manual apenas após snapshot, em laboratório.

## Assinatura (administrador)

Gerar e guardar a chave privada fora do Git e fora dos appliances:

```sh
umask 077
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out argws-private.pem
openssl pkey -in argws-private.pem -pubout -out argws-public.pem
openssl dgst -sha256 argws-public.pem
```

Distribuir a chave pública por canal confiável e conferir a impressão digital.
Não obter a raiz de confiança automaticamente do mesmo release que será verificado.
Somente depois de aprovar os testes do commit, o responsável pode assinar o
Transformer construído e publicar a tag com o catálogo e assinatura:

```sh
python3 scripts/package_transformer.py
python3 scripts/sign-update.py dist/ARGWS-Firewall-Transformer-0.3.3-dev.tar.gz \
  --key /caminho-seguro/argws-private.pem --version 0.3.3 --out signed
gh release create argws-update-v0.3.3-candidate \
  dist/ARGWS-Firewall-Transformer-0.3.3-dev.tar.gz signed/argws-update.json signed/argws-update.sig \
  --repo wkarts/ARGWS-Firewall --target COMMIT_HOMOLOGADO --prerelease
```

Não sobrescrever tags ou artefatos existentes. A assinatura expira em 30 dias;
renovar mediante publicação de nova versão. Nenhuma chave real foi criada ou
cadastrada no repositório. O processo preserva a verificação de assinatura
original dos pacotes upstream.

Na VM descartável, depois de verificar a origem da chave (exemplo para
uma instalação anterior a 0.3.3):

```sh
python3 /usr/local/share/argws-firewall/argws-update.py check \
  --tag argws-update-v0.3.3-candidate --installed 0.3.2 --upstream 26.7 \
  --key /root/argws-public.pem
```

Trocar `check` por `download --output /root` para baixar explicitamente.
O Transformer verifica todos os hashes antes de alterar um appliance. Não aplique
diretamente na rede em uso; o rollback integral continua sendo a restauração de
snapshot, após preservar configuração.

## Limites e próximos passos

Não é um mirror nativo completo de firmware. ISO, kernel, base FreeBSD,
metadados de pkg e plugins precisam de um canal ARGWS assinado e compatível.
Por enquanto, **não mudar o firmware mirror para uma URL de GitHub Releases**:
o firmware nativo espera estrutura de repositório diferente. A manutenção
original autenticada permanece disponível manualmente, sem desativar
assinaturas; atualização upstream pode sobrescrever o Transformer e exige
homologação/reaplicação. Não há atualização automática ARGWS em produção.
