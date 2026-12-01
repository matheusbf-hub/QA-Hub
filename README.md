# QA Hub

Plataforma web para gerenciamento de chamados e testes de qualidade.

## Configura??o local

1. Instale as depend?ncias: `python -m pip install -r requirements.txt`.
2. Defina `DJANGO_SECRET_KEY` com uma chave secreta exclusiva para este ambiente e `QA_DB_PASSWORD` com a senha do PostgreSQL configurado em `QA/QA/settings.py`.
3. A partir da raiz do reposit?rio, execute `python QA/manage.py migrate` e depois `python QA/manage.py runserver`.

N?o armazene chaves, senhas ou arquivos de ambiente no Git.
