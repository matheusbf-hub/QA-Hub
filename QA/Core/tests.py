import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Time,
    acao,
    build,
    chamado,
    casoteste,
    evidencia,
    ExecucaoTeste,
    grupo,
    historico,
    module,
    planoteste,
    projeto,
    subgrupo,
    usuario,
    versao,
)


class CadastroUsuarioTests(TestCase):
    def setUp(self):
        self.time = Time.objects.create(codigo="equipe-qa", nome="Equipe QA")

    def test_tela_de_login_carrega(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="app-header"')
        self.assertContains(response, 'href="/cadastro/"')
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')

    def test_visitante_e_redirecionado_para_login_do_sistema(self):
        response = self.client.get(reverse("home"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next=/",
        )

    def test_login_autentica_conta_cadastrada(self):
        user = get_user_model().objects.create_user(
            username="ana",
            password="Senha-forte-987!",
        )

        response = self.client.post(
            reverse("login"),
            {"username": "ana", "password": "Senha-forte-987!"},
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_login_autentica_por_email_sem_diferenciar_maiusculas(self):
        user = get_user_model().objects.create_user(
            username="ana",
            email="ana@example.com",
            password="Senha-forte-987!",
        )

        response = self.client.post(
            reverse("login"),
            {"username": "ANA@EXAMPLE.COM", "password": "Senha-forte-987!"},
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_login_por_email_rejeita_enderecos_duplicados(self):
        user_model = get_user_model()
        user_model.objects.create_user(
            username="ana",
            email="ana@example.com",
            password="Senha-forte-987!",
        )
        user_model.objects.create_user(
            username="outra-ana",
            email="ana@example.com",
            password="Outra-senha-forte-987!",
        )

        response = self.client.post(
            reverse("login"),
            {"username": "ana@example.com", "password": "Senha-forte-987!"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_cadastro_cria_conta_perfil_e_autentica(self):
        response = self.client.post(
            reverse("cadastro_usuario"),
            {
                "nome": "Ana Silva",
                "email": "ana@example.com",
                "username": "ana",
                "time": self.time.pk,
                "password1": "Senha-forte-987!",
                "password2": "Senha-forte-987!",
            },
        )

        self.assertRedirects(response, reverse("home"))
        user = get_user_model().objects.get(username="ana")
        profile = usuario.objects.get(email="ana@example.com")
        self.assertEqual(profile.nome, "Ana Silva")
        self.assertEqual(profile.time, self.time)
        self.assertEqual(profile.auth_user, user)
        self.assertEqual(user.perfil_core, profile)
        self.assertEqual(user.first_name, "Ana Silva")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_perfil_edita_dados_cadastrais_sem_trocar_senha(self):
        user = get_user_model().objects.create_user(
            username="ana-login",
            password="Senha-forte-987!",
        )
        profile = usuario.objects.create(
            codigo="perfil-edicao",
            nome="Ana Silva",
            email="ana@example.com",
            auth_user=user,
            time=self.time,
        )
        self.client.force_login(user)
        outro_time = Time.objects.create(
            codigo="equipe-qa-nova",
            nome="Equipe QA nova",
        )

        response = self.client.post(
            reverse("editar_perfil"),
            {
                "action": "profile",
                "nome": "Ana",
                "sobrenome": "Souza",
                "email": "ana.souza@example.com",
                "username": "ana-login-novo",
                "usuario": "ana-perfil",
                "time": outro_time.pk,
            },
        )

        self.assertRedirects(response, reverse("editar_perfil"))
        profile.refresh_from_db()
        user.refresh_from_db()
        self.assertEqual(profile.nome, "Ana")
        self.assertEqual(profile.sobrenome, "Souza")
        self.assertEqual(profile.email, "ana.souza@example.com")
        self.assertEqual(profile.time, outro_time)
        self.assertEqual(profile.usuario, "ana-perfil")
        self.assertEqual(user.username, "ana-login-novo")
        self.assertEqual(user.first_name, "Ana")
        self.assertEqual(user.last_name, "Souza")
        self.assertEqual(user.email, "ana.souza@example.com")
        self.assertTrue(user.check_password("Senha-forte-987!"))

    def test_editar_perfil_apresenta_abas_separadas(self):
        user = get_user_model().objects.create_user(
            username="ana-login",
            password="Senha-forte-987!",
        )
        usuario.objects.create(
            codigo="perfil-abas",
            nome="Ana Silva",
            email="ana@example.com",
            auth_user=user,
            time=self.time,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("editar_perfil"))
        self.assertContains(response, "Sobrenome")
        self.assertContains(response, 'name="sobrenome"')
        self.assertNotContains(response, 'name="old_password"')

        response = self.client.get(
            reverse("editar_perfil"),
            {"aba": "senha"},
        )
        self.assertContains(response, 'name="old_password"')
        self.assertNotContains(response, 'name="sobrenome"')

    def test_usuario_do_perfil_rejeita_valor_duplicado(self):
        user = get_user_model().objects.create_user(
            username="ana-login",
            password="Senha-forte-987!",
        )
        usuario.objects.create(
            codigo="perfil-existente",
            usuario="usuario-em-uso",
            nome="Outra pessoa",
            email="outra@example.com",
            time=self.time,
        )
        profile = usuario.objects.create(
            codigo="perfil-edicao",
            nome="Ana Silva",
            email="ana@example.com",
            auth_user=user,
            time=self.time,
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("editar_perfil"),
            {
                "action": "password",
                "old_password": "senha-incorreta",
                "new_password1": "Nova-senha-forte-456!",
                "new_password2": "Nova-senha-forte-456!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            response.context["password_form"].has_error("old_password")
        )
        user.refresh_from_db()
        self.assertTrue(user.check_password("Senha-forte-987!"))

        response = self.client.post(
            reverse("editar_perfil"),
            {
                "action": "profile",
                "nome": "Ana Silva",
                "sobrenome": "",
                "email": "ana@example.com",
                "username": "ana-login",
                "usuario": "usuario-em-uso",
                "time": self.time.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].has_error("usuario", "unique"))
        profile.refresh_from_db()
        self.assertIsNone(profile.usuario)

    def test_alterar_senha_exige_senha_atual_e_mantem_sessao(self):
        user = get_user_model().objects.create_user(
            username="ana-login",
            password="Senha-forte-987!",
        )
        usuario.objects.create(
            codigo="perfil-senha",
            nome="Ana Silva",
            email="ana@example.com",
            auth_user=user,
            time=self.time,
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("editar_perfil"),
            {
                "action": "password",
                "old_password": "Senha-forte-987!",
                "new_password1": "Nova-senha-forte-456!",
                "new_password2": "Nova-senha-forte-456!",
            },
        )

        self.assertRedirects(
            response,
            f"{reverse('editar_perfil')}?aba=senha",
        )
        user.refresh_from_db()
        self.assertTrue(user.check_password("Nova-senha-forte-456!"))
        self.assertEqual(
            self.client.get(
                reverse("editar_perfil"),
                {"aba": "senha"},
            ).status_code,
            200,
        )

    def test_cadastro_usuario_exibe_atalho_para_modal_de_time(self):
        response = self.client.get(reverse("cadastro_usuario"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-open-time-dialog')
        self.assertContains(response, 'data-time-dialog')
        self.assertContains(response, 'js/cadastro_usuario.js')

    def test_cadastro_rejeita_senhas_diferentes(self):
        response = self.client.post(
            reverse("cadastro_usuario"),
            {
                "nome": "Ana Silva",
                "email": "ana@example.com",
                "username": "ana",
                "time": self.time.pk,
                "password1": "Senha-forte-987!",
                "password2": "Outra-senha-987!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="ana").exists())
        self.assertFalse(usuario.objects.filter(email="ana@example.com").exists())


class CadastroTimeTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="gestor",
            password="Senha-forte-987!",
        )

    def test_pagina_de_cadastro_de_time_e_publica(self):
        response = self.client.get(reverse("cadastro_time"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cadastrar time")

    def test_usuario_autenticado_pode_cadastrar_time(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("cadastro_time"),
            {"nome": "Equipe de Qualidade"},
            follow=True,
        )

        self.assertRedirects(response, reverse("cadastro_time"))
        time = Time.objects.get(nome="Equipe de Qualidade")
        self.assertEqual(len(time.codigo), 32)
        self.assertContains(response, "cadastrado com sucesso")

    def test_cadastro_ajax_retorna_time_para_seletor(self):
        response = self.client.post(
            reverse("cadastro_time"),
            {"nome": "Time de Automação"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["time"]["nome"], "Time de Automação")
        self.assertTrue(Time.objects.filter(nome="Time de Automação").exists())

    def test_cadastro_ajax_retorna_erros_de_validacao(self):
        response = self.client.post(
            reverse("cadastro_time"),
            {"nome": ""},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("nome", response.json()["errors"])


class CadastroCatalogosTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="catalogo",
            password="Senha-forte-987!",
        )
        self.client.force_login(self.user)
        self.time = Time.objects.create(codigo="time-catalogo", nome="Time QA")
        self.classificacao = grupo.objects.create(
            codigo="classificacao-qa",
            nome="Suporte",
            descricao="Chamados de suporte",
            time=self.time,
        )

    def test_menu_cadastros_exibe_todas_as_telas(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashbord.html")
        self.assertContains(response, "Visão geral")
        html = response.content.decode()
        self.assertLess(
            html.index("<span>Cadastros</span>"),
            html.index("<span>Chamados</span>"),
        )
        for route_name in (
            "cadastro_time",
            "cadastro_projeto",
            "cadastro_modulo",
            "cadastro_versao",
            "cadastro_classificacao",
            "cadastro_acao",
            "cadastro_subgrupo",
        ):
            self.assertContains(response, reverse(route_name))

    def test_rotas_de_catalogo_exigem_login(self):
        self.client.logout()

        for route_name in (
            "cadastro_modulo",
            "cadastro_projeto",
            "cadastro_versao",
            "cadastro_classificacao",
            "cadastro_acao",
            "cadastro_subgrupo",
        ):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 302)

    def test_cadastra_modulo_associado_ao_time(self):
        response = self.client.post(
            reverse("cadastro_modulo"),
            {
                "nome": "Portal QA",
                "descricao": "Aplicação de qualidade",
                "time": self.time.pk,
            },
        )

        self.assertRedirects(response, reverse("cadastro_modulo"))
        item = module.objects.get(nome="Portal QA")
        self.assertEqual(item.time, self.time)
        self.assertEqual(len(item.codigo), 32)

    def test_cadastra_edita_e_lista_projeto(self):
        response = self.client.get(reverse("cadastro_projeto"))
        self.assertTemplateUsed(response, "cadastros/projeto.html")
        self.assertContains(response, "Projetos cadastrados")

        response = self.client.post(
            reverse("cadastro_projeto"),
            {"nome": "QA Hub"},
        )

        self.assertRedirects(response, reverse("cadastro_projeto"))
        item = projeto.objects.get(nome="QA Hub")
        self.assertEqual(len(item.codigo), 32)
        response = self.client.get(reverse("cadastro_projeto"))
        self.assertContains(response, "QA Hub")

        response = self.client.post(
            reverse("editar_projeto", args=[item.pk]),
            {"nome": "QA Hub 2"},
        )
        self.assertRedirects(response, reverse("cadastro_projeto"))
        item.refresh_from_db()
        self.assertEqual(item.nome, "QA Hub 2")
        self.assertEqual(str(item), "Projeto: QA Hub 2")

    def test_excluir_projeto_avisa_e_remove_chamados_vinculados(self):
        item_projeto = projeto.objects.create(codigo="projeto-excluir", nome="Projeto")
        perfil = usuario.objects.create(
            codigo="perfil-projeto",
            nome="Usuário QA",
            email="qa-projeto@example.com",
            time=self.time,
        )
        item_subgrupo = subgrupo.objects.create(
            codigo="subgrupo-projeto",
            nome="Geral",
            descricao="Assuntos gerais",
            grupo=self.classificacao,
        )
        item_acao = acao.objects.create(
            codigo="acao-projeto",
            nome="Atualizar",
            descricao="Atualizar sistema",
        )
        item_chamado = chamado.objects.create(
            codigo="chamado-projeto",
            titulo="Atualizar ambiente",
            descricao="Atualizar projeto",
            criado_por=perfil,
            atribuido_para=perfil,
            projeto=item_projeto,
            data_previsao="2026-12-15T09:00:00+00:00",
            grupo=self.classificacao,
            subgrupo=item_subgrupo,
            acao=item_acao,
        )
        url = reverse("excluir_projeto", args=[item_projeto.pk])

        response = self.client.get(url)
        self.assertContains(response, "Todos os chamados vinculados a este projeto")

        response = self.client.post(url)

        self.assertRedirects(response, reverse("cadastro_projeto"))
        self.assertFalse(projeto.objects.filter(pk=item_projeto.pk).exists())
        self.assertFalse(chamado.objects.filter(pk=item_chamado.pk).exists())

    def test_cadastra_edita_e_lista_versao(self):
        response = self.client.get(reverse("cadastro_versao"))
        self.assertTemplateUsed(response, "cadastros/versão.html")
        self.assertContains(response, "Versões cadastradas")

        response = self.client.post(
            reverse("cadastro_versao"),
            {
                "nome": "2.0.0",
                "descricao": "Versão principal",
                "data_lancamento": "2026-12-01T09:30",
                "time": self.time.pk,
            },
        )

        self.assertRedirects(response, reverse("cadastro_versao"))
        item = versao.objects.get(nome="2.0.0")
        self.assertEqual(item.time, self.time)
        self.assertEqual(len(item.codigo), 32)
        response = self.client.get(reverse("cadastro_versao"))
        self.assertContains(response, "2.0.0")
        self.assertContains(response, "Versão principal")
        self.assertContains(response, "01/12/2026 09:30")

        response = self.client.post(
            reverse("editar_versao", args=[item.pk]),
            {
                "nome": "2.1.0",
                "descricao": "Correções e melhorias",
                "data_lancamento": "2026-12-15T10:00",
                "time": self.time.pk,
            },
        )
        self.assertRedirects(response, reverse("cadastro_versao"))
        item.refresh_from_db()
        self.assertEqual(item.nome, "2.1.0")

    def test_excluir_versao_avisa_e_remove_chamados_vinculados(self):
        item_versao = versao.objects.create(
            codigo="versao-excluir",
            nome="1.0.0",
            descricao="Versão antiga",
            data_lancamento="2026-01-01T09:00:00+00:00",
            time=self.time,
        )
        perfil = usuario.objects.create(
            codigo="perfil-versao",
            nome="Usuário QA",
            email="qa-versao@example.com",
            time=self.time,
        )
        item_subgrupo = subgrupo.objects.create(
            codigo="subgrupo-versao",
            nome="Geral",
            descricao="Assuntos gerais",
            grupo=self.classificacao,
        )
        item_acao = acao.objects.create(
            codigo="acao-versao",
            nome="Atualizar",
            descricao="Atualizar sistema",
        )
        item_chamado = chamado.objects.create(
            codigo="chamado-versao",
            titulo="Atualizar ambiente",
            descricao="Atualizar para a versão nova",
            criado_por=perfil,
            atribuido_para=perfil,
            versao=item_versao,
            data_previsao="2026-12-15T09:00:00+00:00",
            grupo=self.classificacao,
            subgrupo=item_subgrupo,
            acao=item_acao,
        )
        url = reverse("excluir_versao", args=[item_versao.pk])

        response = self.client.get(url)
        self.assertContains(response, "Todos os chamados vinculados a esta versão")

        response = self.client.post(url)

        self.assertRedirects(response, reverse("cadastro_versao"))
        self.assertFalse(versao.objects.filter(pk=item_versao.pk).exists())
        self.assertFalse(chamado.objects.filter(pk=item_chamado.pk).exists())

    def test_cadastra_classificacao_associada_ao_time(self):
        response = self.client.get(reverse("cadastro_classificacao"))
        self.assertTemplateUsed(response, "cadastros/grupo.html")
        self.assertContains(response, "Cadastrar grupo")
        self.assertContains(response, "Grupos cadastrados")

        response = self.client.post(
            reverse("cadastro_classificacao"),
            {
                "nome": "Financeiro",
                "descricao": "Grupo financeiro",
                "time": self.time.pk,
            },
        )

        self.assertRedirects(response, reverse("cadastro_classificacao"))
        item = grupo.objects.get(nome="Financeiro")
        self.assertEqual(item.time, self.time)

    def test_cadastra_acao(self):
        response = self.client.post(
            reverse("cadastro_acao"),
            {"nome": "Corrigir", "descricao": "Corrigir comportamento"},
        )

        self.assertRedirects(response, reverse("cadastro_acao"))
        item = acao.objects.get(nome="Corrigir")
        self.assertEqual(len(item.codigo), 32)

    def test_cadastra_subgrupo_na_classificacao(self):
        response = self.client.post(
            reverse("cadastro_subgrupo"),
            {
                "nome": "Acesso",
                "descricao": "Acesso ao sistema",
                "grupo": self.classificacao.pk,
            },
        )

        self.assertRedirects(response, reverse("cadastro_subgrupo"))
        item = subgrupo.objects.get(nome="Acesso")
        self.assertEqual(item.grupo, self.classificacao)


class ChamadosWorkflowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="qa-user",
            password="Senha-forte-987!",
            email="qa@example.com",
        )
        self.time = Time.objects.create(codigo="time-chamados", nome="Time QA")
        self.profile = usuario.objects.create(
            codigo="perfil-chamados",
            nome="QA User",
            email=self.user.email,
            auth_user=self.user,
            time=self.time,
        )
        self.classificacao = grupo.objects.create(
            codigo="grupo-chamados",
            nome="Defeito",
            descricao="Falha encontrada",
            time=self.time,
        )
        self.subgrupo = subgrupo.objects.create(
            codigo="subgrupo-chamados",
            nome="Autenticação",
            descricao="Acesso ao sistema",
            grupo=self.classificacao,
        )
        self.acao = acao.objects.create(
            codigo="acao-chamados",
            nome="Corrigir",
            descricao="Corrigir a falha",
        )
        self.modulo = module.objects.create(
            codigo="modulo-chamados",
            nome="Portal QA",
            descricao="Aplicação de qualidade",
            time=self.time,
        )
        self.versao = versao.objects.create(
            codigo="versao-chamados",
            nome="2.0",
            descricao="Versão principal",
            data_lancamento="2026-12-01T09:00:00+00:00",
            time=self.time,
        )
        self.projeto = projeto.objects.create(
            codigo="projeto-chamados",
            nome="QA Hub",
        )
        self.client.force_login(self.user)

    def _dados_chamado(self, **overrides):
        data = {
            "titulo": "Falha no login",
            "descricao": "O login rejeita credenciais válidas.",
            "data_previsao": "2026-12-01T10:30",
            "grupo": self.classificacao.pk,
            "subgrupo": self.subgrupo.pk,
            "acao": self.acao.pk,
            "prioridade": "1",
            "impacto": "1",
            "atribuido_para": self.profile.pk,
        }
        data.update(overrides)
        return data

    def _criar_chamado(self, **overrides):
        dados = {
            "codigo": "chamado-" + str(chamado.objects.count()),
            "titulo": "Falha no login",
            "descricao": "O login rejeita credenciais válidas.",
            "status": 1,
            "criado_por": self.profile,
            "atribuido_para": self.profile,
            "data_previsao": "2026-12-01T10:30:00+00:00",
            "grupo": self.classificacao,
            "subgrupo": self.subgrupo,
            "acao": self.acao,
        }
        dados.update(overrides)
        return chamado.objects.create(**dados)

    def test_dashboard_apresenta_metricas_reais_do_time(self):
        item = self._criar_chamado(versao=self.versao)
        item.status = 4
        item.save(update_fields=["status"])
        plano = planoteste.objects.create(
            codigo="plano-dashboard",
            chamado=item,
            criado_por=self.profile,
            nome="Plano de regressão",
            objetivo="Confirmar a estabilidade",
            escopo="Validar a versão",
            time=self.time,
        )
        casoteste.objects.create(
            codigo="caso-dashboard",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Validar login",
            descricao="Executar login",
            resultado_esperado="Acesso permitido",
            resultado_obtido="Acesso permitido",
            status=casoteste.STATUS_APROVADO,
        )
        historico.objects.create(
            codigo="historico-dashboard",
            chamado=item,
            descricao_alteracao="Chamado concluído.",
        )

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashbord.html")
        self.assertEqual(response.context["total_chamados"], 1)
        self.assertEqual(response.context["total_casos"], 1)
        self.assertEqual(response.context["casos_aprovados"], 1)
        self.assertEqual(response.context["coverage_percent"], 100)
        self.assertEqual(response.context["release_progress"], 100)
        self.assertContains(response, "2.0")
        self.assertContains(response, "Chamados recentes")
        self.assertNotContains(response, 'href="#release-quality"')
        self.assertContains(
            response,
            (
                f'href="{reverse("relatorio_qualidade_versao")}'
                f'?versao={self.versao.pk}"'
            ),
        )

    def test_dashboard_usa_apenas_chamados_associados_ao_ultimo_build(self):
        build_item = build.objects.create(
            codigo="build-dashboard",
            versao=self.versao,
            nome="2.0.0-rc-dashboard",
        )
        chamado_no_build = self._criar_chamado(
            titulo="Chamado associado ao build",
            versao=self.versao,
            build=build_item,
        )
        chamado_sem_build = self._criar_chamado(
            titulo="Chamado sem build",
            versao=self.versao,
        )
        casos = []
        for index, item in enumerate(
            (chamado_no_build, chamado_sem_build),
            start=1,
        ):
            plano = planoteste.objects.create(
                codigo=f"plano-dashboard-build-{index}",
                chamado=item,
                criado_por=self.profile,
                nome=f"Plano {index}",
                objetivo="Validar o build",
                escopo="Fluxo de teste",
                time=self.time,
            )
            casos.append(
                casoteste.objects.create(
                    codigo=f"caso-dashboard-build-{index}",
                    plano_teste=plano,
                    criado_por=self.profile,
                    nome=f"Caso {index}",
                    descricao="Executar a validação.",
                    resultado_esperado="Acesso permitido.",
                    resultado_obtido="Acesso permitido.",
                    status=casoteste.STATUS_APROVADO,
                )
            )
        ExecucaoTeste.objects.create(
            codigo="execucao-dashboard-build",
            caso_teste=casos[0],
            build=build_item,
            status=casoteste.STATUS_APROVADO,
            resultado_obtido="Acesso permitido.",
        )

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["latest_build"], build_item)
        self.assertEqual(response.context["release_test_progress"], 100)

    def test_chamado_pode_ser_associado_a_build_da_sua_versao(self):
        build_item = build.objects.create(
            codigo="build-chamado-form",
            versao=self.versao,
            nome="2.0.0-rc3",
        )
        item = self._criar_chamado(versao=self.versao)
        edit_url = reverse("editar_chamado", args=[item.pk])
        dados = self._dados_chamado(
            versao=self.versao.pk,
            build=build_item.pk,
            status=str(item.status),
        )

        response = self.client.post(edit_url, dados)

        self.assertRedirects(response, edit_url)
        item.refresh_from_db()
        self.assertEqual(item.build_id, build_item.pk)
        self.assertTrue(
            item.historicos.filter(
                descricao_alteracao__contains="Build: de 'Não informado'",
            ).exists()
        )
        self.assertContains(self.client.get(edit_url), "2.0.0-rc3")

        outra_versao = versao.objects.create(
            codigo="versao-build-incompativel",
            nome="3.0",
            descricao="Outra versão",
            data_lancamento="2026-12-02T09:00:00+00:00",
            time=self.time,
        )
        build_incompativel = build.objects.create(
            codigo="build-versao-incompativel",
            versao=outra_versao,
            nome="3.0-rc1",
        )
        dados["build"] = build_incompativel.pk
        response = self.client.post(edit_url, dados)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "O build deve pertencer à versão selecionada no chamado.",
        )
        item.refresh_from_db()
        self.assertEqual(item.build_id, build_item.pk)

    def test_nao_registra_execucao_sem_build_associado_ao_chamado(self):
        item = self._criar_chamado(versao=self.versao)
        plano = planoteste.objects.create(
            codigo="plano-sem-build",
            chamado=item,
            criado_por=self.profile,
            nome="Plano sem build",
            objetivo="Validar o fluxo",
            escopo="Execução",
            time=self.time,
        )
        caso = casoteste.objects.create(
            codigo="caso-sem-build",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Caso sem build",
            descricao="Executar o fluxo.",
            resultado_esperado="Execução bloqueada.",
        )

        response = self.client.post(
            reverse(
                "registrar_execucao_teste",
                args=[plano.pk, caso.pk],
            ),
            {
                f"execucao-{caso.pk}-status": casoteste.STATUS_APROVADO,
                f"execucao-{caso.pk}-resultado_obtido": "Aprovado.",
            },
        )

        self.assertRedirects(response, reverse("casos_teste", args=[plano.pk]))
        self.assertFalse(ExecucaoTeste.objects.filter(caso_teste=caso).exists())

    def test_builds_podem_ser_cadastrados_editados_e_nao_duplicados(self):
        builds_url = reverse(
            "gerenciar_builds",
            args=[self.versao.pk],
        )
        response = self.client.post(
            builds_url,
            {
                "nome": "2.0.1-rc1",
                "descricao": "Primeiro candidato.",
            },
        )
        self.assertRedirects(response, builds_url)
        build_item = build.objects.get(
            versao=self.versao,
            nome="2.0.1-rc1",
        )

        edit_url = reverse(
            "editar_build",
            args=[self.versao.pk, build_item.pk],
        )
        response = self.client.post(
            edit_url,
            {
                "nome": "2.0.1",
                "descricao": "Candidato atualizado.",
            },
        )
        self.assertRedirects(response, builds_url)
        build_item.refresh_from_db()
        self.assertEqual(build_item.nome, "2.0.1")
        self._criar_chamado(
            versao=self.versao,
            build=build_item,
        )
        response = self.client.get(builds_url)
        self.assertContains(response, "chamado associado")
        self.assertEqual(response.context["builds"][0].chamados.count(), 1)

        build.objects.create(
            codigo="build-duplicado",
            versao=self.versao,
            nome="2.0.2",
        )
        response = self.client.post(
            builds_url,
            {
                "nome": "2.0.2",
                "descricao": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Este build já está cadastrado para esta versão.",
        )

    def test_excluir_build_desassocia_chamado_sem_remove_lo(self):
        build_item = build.objects.create(
            codigo="build-exclusao-chamado",
            versao=self.versao,
            nome="2.0.0-excluir",
        )
        item = self._criar_chamado(
            versao=self.versao,
            build=build_item,
        )
        excluir_url = reverse(
            "excluir_build",
            args=[self.versao.pk, build_item.pk],
        )
        response = self.client.get(excluir_url)
        self.assertContains(
            response,
            "Os chamados vinculados permanecerão cadastrados",
        )

        response = self.client.post(excluir_url)

        self.assertRedirects(
            response,
            reverse("gerenciar_builds", args=[self.versao.pk]),
        )
        item.refresh_from_db()
        self.assertIsNone(item.build_id)
        self.assertTrue(chamado.objects.filter(pk=item.pk).exists())

    def test_relatorio_isola_execucoes_por_build_e_calcula_metricas(self):
        primeiro_build = build.objects.create(
            codigo="build-relatorio-1",
            versao=self.versao,
            nome="2.0.0-rc1",
        )
        segundo_build = build.objects.create(
            codigo="build-relatorio-2",
            versao=self.versao,
            nome="2.0.0-rc2",
        )
        casos = []
        for index, build_item in enumerate(
            (primeiro_build, segundo_build),
            start=1,
        ):
            item = self._criar_chamado(
                titulo=f"Chamado do build {index}",
                versao=self.versao,
                build=build_item,
            )
            plano = planoteste.objects.create(
                codigo=f"plano-relatorio-build-{index}",
                chamado=item,
                criado_por=self.profile,
                nome=f"Plano de regressão {index}",
                objetivo="Validar a versão",
                escopo="Fluxo de autenticação",
                time=self.time,
            )
            casos.append(
                casoteste.objects.create(
                    codigo=f"caso-relatorio-{index}",
                    plano_teste=plano,
                    criado_por=self.profile,
                    nome=f"Caso {index}",
                    descricao="Executar a validação.",
                    resultado_esperado="Resultado esperado.",
                )
            )

        self.client.post(
            reverse(
                "registrar_execucao_teste",
                args=[casos[0].plano_teste_id, casos[0].pk],
            ),
            {
                f"execucao-{casos[0].pk}-resultado_obtido": "Aprovado.",
                f"execucao-{casos[0].pk}-status": casoteste.STATUS_APROVADO,
                f"execucao-{casos[0].pk}-observacao": "",
            },
        )
        self.client.post(
            reverse(
                "registrar_execucao_teste",
                args=[casos[1].plano_teste_id, casos[1].pk],
            ),
            {
                f"execucao-{casos[1].pk}-resultado_obtido": "Falhou.",
                f"execucao-{casos[1].pk}-status": casoteste.STATUS_REPROVADO,
                f"execucao-{casos[1].pk}-observacao": "Falha reproduzida.",
            },
        )

        relatorio_url = reverse("relatorio_qualidade_versao")
        response = self.client.get(
            relatorio_url,
            {"versao": self.versao.pk, "build": primeiro_build.pk},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_chamados"], 1)
        self.assertEqual(
            [item.pk for item in response.context["chamados"]],
            [casos[0].plano_teste.chamado_id],
        )
        self.assertEqual(response.context["total_casos"], 1)
        self.assertEqual(response.context["execucoes_registradas"], 1)
        self.assertEqual(response.context["casos_pendentes"], 0)
        self.assertEqual(response.context["taxa_execucao"], 100)
        self.assertEqual(response.context["taxa_aprovacao_plena"], 100)
        resultados = {
            item["valor"]: item["total"]
            for item in response.context["resultados"]
        }
        self.assertEqual(
            resultados[casoteste.STATUS_APROVADO],
            1,
        )
        self.assertEqual(
            resultados[casoteste.STATUS_REPROVADO],
            0,
        )

        response = self.client.get(
            relatorio_url,
            {"versao": self.versao.pk, "build": segundo_build.pk},
        )
        self.assertEqual(response.context["total_chamados"], 1)
        self.assertEqual(
            [item.pk for item in response.context["chamados"]],
            [casos[1].plano_teste.chamado_id],
        )
        self.assertEqual(response.context["total_casos"], 1)
        self.assertEqual(response.context["execucoes_registradas"], 1)
        self.assertEqual(response.context["taxa_execucao"], 100)
        self.assertEqual(response.context["taxa_aprovacao_plena"], 0)
        resultados = {
            item["valor"]: item["total"]
            for item in response.context["resultados"]
        }
        self.assertEqual(
            resultados[casoteste.STATUS_REPROVADO],
            1,
        )

    def test_quadro_exibe_chamados_em_colunas_por_etapa(self):
        item = self._criar_chamado()
        item.status = 2
        item.save(update_fields=["status"])

        response = self.client.get(reverse("kanban_chamados"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Em Andamento")
        self.assertContains(response, item.titulo)
        self.assertContains(response, "Kanban")
        self.assertContains(response, reverse("novo_chamado"))
        self.assertContains(response, reverse("editar_chamado", args=[item.pk]))
        self.assertContains(response, reverse("excluir_chamado", args=[item.pk]))

    def test_quadro_vazio_mostra_colunas_disponiveis_sem_chamados(self):
        response = self.client.get(reverse("kanban_chamados"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_chamados"], 0)
        self.assertContains(response, "Nenhum chamado corresponde aos filtros atuais")
        self.assertContains(response, 'class="kanban-board"')
        self.assertEqual(response.content.decode().count('class="kanban-board"'), 1)
        self.assertEqual(
            [column["nome"] for column in response.context["colunas"]],
            [name for _, name in chamado.status_choices],
        )
        self.assertTrue(
            all(not column["chamados"] for column in response.context["colunas"])
        )

    def test_quadro_unico_filtra_chamados_por_projeto(self):
        outro_projeto = projeto.objects.create(
            codigo="projeto-outro",
            nome="Automação",
        )
        self._criar_chamado(projeto=self.projeto)
        self._criar_chamado(projeto=outro_projeto)
        self._criar_chamado()

        response = self.client.get(reverse("kanban_chamados"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_chamados"], 3)
        self.assertEqual(response.context["nome_quadro"], "Todos os projetos")
        self.assertEqual(response.content.decode().count('class="kanban-board"'), 1)
        self.assertTrue(
            sum(len(coluna["chamados"]) for coluna in response.context["colunas"])
            == response.context["total_chamados"]
        )
        self.assertContains(response, "Automação")
        self.assertContains(response, "QA Hub")

        response = self.client.get(
            reverse("kanban_chamados"),
            {"projeto": self.projeto.pk},
        )
        self.assertEqual(response.context["total_chamados"], 1)
        self.assertEqual(response.context["nome_quadro"], "QA Hub")

        response = self.client.get(
            reverse("kanban_chamados"),
            {"projeto": "sem-projeto"},
        )
        self.assertEqual(response.context["total_chamados"], 1)
        self.assertEqual(response.context["nome_quadro"], "Sem projeto")
        self.assertContains(response, "Limpar filtro")

    def test_filtro_kanban_exibe_colunas_para_projeto_sem_chamados(self):
        projeto_sem_chamados = projeto.objects.create(
            codigo="projeto-sem-chamados",
            nome="Projeto de outro time",
        )

        response = self.client.get(
            reverse("kanban_chamados"),
            {"projeto": projeto_sem_chamados.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_chamados"], 0)
        self.assertFalse(response.context["filtro_invalido"])
        self.assertEqual(response.context["nome_quadro"], "Projeto de outro time")
        self.assertEqual(
            len(response.context["colunas"]),
            len(chamado.status_choices),
        )

    def test_filtros_kanban_combinam_prioridade_e_versao(self):
        outra_versao = versao.objects.create(
            codigo="versao-kanban-filtro",
            nome="3.0",
            descricao="Versão futura",
            data_lancamento="2027-01-01T09:00:00+00:00",
            time=self.time,
        )
        self._criar_chamado(
            projeto=self.projeto,
            versao=self.versao,
            prioridade=4,
        )
        self._criar_chamado(
            projeto=self.projeto,
            versao=self.versao,
            prioridade=2,
        )
        self._criar_chamado(
            projeto=self.projeto,
            versao=outra_versao,
            prioridade=4,
        )
        self._criar_chamado(versao=self.versao, prioridade=4)
        self._criar_chamado(prioridade=4)

        response = self.client.get(
            reverse("kanban_chamados"),
            {
                "projeto": self.projeto.pk,
                "prioridade": "4",
                "versao": self.versao.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_chamados"], 1)
        self.assertEqual(response.context["nome_quadro"], "QA Hub")
        self.assertEqual(response.context["filtro_prioridade"], "4")
        self.assertEqual(response.context["filtro_versao"], self.versao.pk)
        self.assertContains(response, "Prioridade")
        self.assertContains(response, "Versão")

        response = self.client.get(
            reverse("kanban_chamados"),
            {"versao": "sem-versao"},
        )
        self.assertEqual(response.context["total_chamados"], 1)

    def test_exclusao_de_chamado_pede_confirmacao_e_remove_vinculos(self):
        item = self._criar_chamado()
        plano = planoteste.objects.create(
            codigo="plano-excluir-chamado",
            chamado=item,
            criado_por=self.profile,
            nome="Plano de regressão",
            objetivo="Confirmar a correção",
            escopo="Validar o fluxo corrigido",
            time=self.time,
        )
        caso = casoteste.objects.create(
            codigo="caso-excluir-chamado",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Validar login",
            descricao="Executar login",
            resultado_esperado="Acesso permitido",
        )
        evento = historico.objects.create(
            codigo="historico-excluir-chamado",
            chamado=item,
            descricao_alteracao="Atualização de teste",
        )
        url = reverse("excluir_chamado", args=[item.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Excluir chamado")
        self.assertContains(response, "casos, evidências e o histórico")
        self.assertTrue(chamado.objects.filter(pk=item.pk).exists())

        response = self.client.post(url)

        self.assertRedirects(response, reverse("kanban_chamados"))
        self.assertFalse(chamado.objects.filter(pk=item.pk).exists())
        self.assertFalse(planoteste.objects.filter(pk=plano.pk).exists())
        self.assertFalse(casoteste.objects.filter(pk=caso.pk).exists())
        self.assertFalse(historico.objects.filter(pk=evento.pk).exists())

    def test_exclusao_de_plano_pede_confirmacao_e_remove_casos(self):
        item = self._criar_chamado()
        plano = planoteste.objects.create(
            codigo="plano-excluir",
            chamado=item,
            criado_por=self.profile,
            nome="Plano a excluir",
            objetivo="Confirmar remoção",
            escopo="Plano com casos vinculados",
            time=self.time,
        )
        caso = casoteste.objects.create(
            codigo="caso-plano-excluir",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Caso vinculado",
            descricao="Passos do caso",
            resultado_esperado="Resultado esperado",
        )
        url = reverse("excluir_plano_teste", args=[plano.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Excluir plano de teste")
        self.assertContains(response, "casos de teste e evidências")
        self.assertTrue(planoteste.objects.filter(pk=plano.pk).exists())
        self.assertTrue(casoteste.objects.filter(pk=caso.pk).exists())

        response = self.client.post(url)

        self.assertRedirects(
            response,
            reverse("planos_teste_chamado", args=[item.pk]),
        )
        self.assertFalse(planoteste.objects.filter(pk=plano.pk).exists())
        self.assertFalse(casoteste.objects.filter(pk=caso.pk).exists())

    def test_usuario_nao_acessa_chamados_de_outro_time(self):
        outro_time = Time.objects.create(codigo="time-fora", nome="Outro time")
        outra_classificacao = grupo.objects.create(
            codigo="grupo-fora",
            nome="Outro defeito",
            descricao="Outro time",
            time=outro_time,
        )
        outro_subgrupo = subgrupo.objects.create(
            codigo="subgrupo-fora",
            nome="Outro subgrupo",
            descricao="Outro time",
            grupo=outra_classificacao,
        )
        outro_perfil = usuario.objects.create(
            codigo="perfil-fora",
            nome="Outro usuário",
            email="outro@example.com",
            time=outro_time,
        )
        item = chamado.objects.create(
            codigo="chamado-fora",
            titulo="Chamado privado",
            descricao="Pertence a outro time",
            criado_por=outro_perfil,
            atribuido_para=outro_perfil,
            data_previsao="2026-12-01T10:30:00+00:00",
            grupo=outra_classificacao,
            subgrupo=outro_subgrupo,
            acao=self.acao,
        )
        plano = planoteste.objects.create(
            codigo="plano-fora",
            chamado=item,
            criado_por=outro_perfil,
            nome="Plano privado",
            objetivo="Objetivo privado",
            escopo="Escopo privado",
            time=outro_time,
        )
        caso = casoteste.objects.create(
            codigo="caso-fora",
            plano_teste=plano,
            criado_por=outro_perfil,
            nome="Caso privado",
            descricao="Não deve ser acessível",
            resultado_esperado="Privado",
        )

        response = self.client.get(reverse("kanban_chamados"))
        self.assertNotContains(response, item.titulo)
        self.assertEqual(
            self.client.get(reverse("editar_chamado", args=[item.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("editar_plano_teste", args=[plano.pk])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("excluir_plano_teste", args=[plano.pk])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("excluir_caso_teste", args=[plano.pk, caso.pk])
            ).status_code,
            404,
        )

    def test_cria_chamado_vinculado_ao_usuario_e_time(self):
        response = self.client.post(
            reverse("novo_chamado"),
            self._dados_chamado(),
        )

        item = chamado.objects.get(titulo="Falha no login")
        self.assertRedirects(
            response,
            reverse("editar_chamado", args=[item.pk]),
        )
        self.assertEqual(item.criado_por, self.profile)
        self.assertEqual(item.atribuido_para, self.profile)
        self.assertEqual(item.grupo.time, self.time)
        self.assertEqual(item.status, 1)
        self.assertTrue(item.historicos.filter(descricao_alteracao="Chamado criado.").exists())

    def test_novos_campos_do_chamado_sao_salvos_e_exibidos(self):
        response = self.client.post(
            reverse("novo_chamado"),
            self._dados_chamado(
                projeto=self.projeto.pk,
                modulo=self.modulo.pk,
                versao=self.versao.pk,
                prioridade="4",
                impacto="3",
            ),
        )

        item = chamado.objects.get(titulo="Falha no login")
        self.assertRedirects(
            response,
            reverse("editar_chamado", args=[item.pk]),
        )
        self.assertEqual(item.modulo, self.modulo)
        self.assertEqual(item.versao, self.versao)
        self.assertEqual(item.projeto, self.projeto)
        self.assertEqual(item.get_prioridade_display(), "Urgente")
        self.assertEqual(item.get_impacto_display(), "Alto")

        response = self.client.get(reverse("kanban_chamados"))
        self.assertContains(response, "Portal QA")
        self.assertContains(response, "2.0")
        self.assertContains(response, "Urgente")
        self.assertContains(response, "Alto")
        self.assertContains(response, "QA Hub")

        response = self.client.get(reverse("editar_chamado", args=[item.pk]))
        self.assertContains(response, 'name="modulo"')
        self.assertContains(response, 'name="versao"')
        self.assertContains(response, 'name="prioridade"')
        self.assertContains(response, 'name="impacto"')
        self.assertContains(response, 'name="projeto"')

    def test_alteracoes_dos_novos_campos_entram_no_historico(self):
        item = self._criar_chamado()

        response = self.client.post(
            reverse("editar_chamado", args=[item.pk]),
            self._dados_chamado(
                projeto=self.projeto.pk,
                modulo=self.modulo.pk,
                versao=self.versao.pk,
                prioridade="4",
                impacto="3",
                status="1",
            ),
        )

        self.assertRedirects(response, reverse("editar_chamado", args=[item.pk]))
        evento = item.historicos.latest("data_alteracao")
        self.assertIn("Módulo: de 'Não informado' para 'Portal QA'", evento.descricao_alteracao)
        self.assertIn("Versão: de 'Não informado' para '2.0'", evento.descricao_alteracao)
        self.assertIn("Projeto: de 'Não informado' para 'QA Hub'", evento.descricao_alteracao)
        self.assertIn("Prioridade: de 'Baixa' para 'Urgente'", evento.descricao_alteracao)
        self.assertIn("Impacto: de 'Baixo' para 'Alto'", evento.descricao_alteracao)

    def test_formulario_limita_modulo_e_versao_ao_time_do_usuario(self):
        outro_time = Time.objects.create(codigo="time-versao-fora", nome="Outro time")
        modulo_externo = module.objects.create(
            codigo="modulo-fora",
            nome="Módulo privado",
            descricao="Outro time",
            time=outro_time,
        )
        versao_externa = versao.objects.create(
            codigo="versao-fora",
            nome="9.0",
            descricao="Outra equipe",
            data_lancamento="2026-12-01T09:00:00+00:00",
            time=outro_time,
        )

        response = self.client.post(
            reverse("novo_chamado"),
            self._dados_chamado(
                modulo=modulo_externo.pk,
                versao=versao_externa.pk,
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(chamado.objects.exists())

    def test_nao_aceita_subgrupo_de_outra_classificacao(self):
        outra_classificacao = grupo.objects.create(
            codigo="grupo-outro",
            nome="Outro",
            descricao="Outra classificação",
            time=self.time,
        )
        outro_subgrupo = subgrupo.objects.create(
            codigo="subgrupo-outro",
            nome="Outro",
            descricao="Outro subgrupo",
            grupo=outra_classificacao,
        )

        response = self.client.post(
            reverse("novo_chamado"),
            self._dados_chamado(subgrupo=outro_subgrupo.pk),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "pertencente ao grupo escolhido")
        self.assertFalse(chamado.objects.exists())

    def test_altera_etapa_e_grava_data_de_conclusao(self):
        item = self._criar_chamado()

        response = self.client.post(
            reverse("editar_chamado", args=[item.pk]),
            self._dados_chamado(status="4", titulo="Login - correção"),
        )

        self.assertRedirects(response, reverse("editar_chamado", args=[item.pk]))
        item.refresh_from_db()
        self.assertEqual(item.status, 4)
        self.assertIsNotNone(item.data_conclusao)
        self.assertTrue(
            item.historicos.filter(
                descricao_alteracao__contains="para 'Concluído'"
            ).exists()
        )
        response = self.client.get(reverse("editar_chamado", args=[item.pk]))
        self.assertContains(response, "Situação")
        self.assertContains(response, 'name="status"')
        self.assertContains(response, "Alterar situação")
        self.assertContains(
            response,
            reverse("alterar_status_chamado", args=[item.pk]),
        )
        self.assertContains(response, "Histórico de alterações")
        self.assertContains(response, 'class="ticket-detail-layout"')
        self.assertContains(response, 'class="workflow-section ticket-history-panel"')
        self.assertContains(response, 'class="ticket-history-marker"')
        self.assertContains(response, "Título: de")
        self.assertContains(response, "Login - correção")

    def test_altera_situacao_pelo_painel_do_chamado(self):
        item = self._criar_chamado()
        url_edicao = reverse("editar_chamado", args=[item.pk])

        response = self.client.post(
            reverse("alterar_status_chamado", args=[item.pk]),
            {"status": "2", "next": url_edicao},
        )

        self.assertRedirects(response, url_edicao)
        item.refresh_from_db()
        self.assertEqual(item.status, 2)
        self.assertIsNone(item.data_conclusao)
        self.assertTrue(
            item.historicos.filter(
                descricao_alteracao=(
                    "Situação: de 'Aberto' para 'Em Andamento'."
                )
            ).exists()
        )

    def test_altera_responsavel_pelo_painel_de_rastreabilidade(self):
        item = self._criar_chamado()
        novo_responsavel = usuario.objects.create(
            codigo="responsavel-alternativo",
            nome="Ana",
            sobrenome="Souza",
            email="ana-responsavel@example.com",
            time=self.time,
        )
        outro_time = Time.objects.create(
            codigo="equipe-responsavel-externa",
            nome="Equipe externa",
        )
        responsavel_externo = usuario.objects.create(
            codigo="responsavel-externo",
            nome="Pessoa externa",
            email="externo@example.com",
            time=outro_time,
        )
        edit_url = reverse("editar_chamado", args=[item.pk])
        alteracao_url = reverse("alterar_responsavel_chamado", args=[item.pk])

        response = self.client.get(edit_url)
        self.assertContains(response, "Atribuído a")
        self.assertContains(response, self.profile.nome)
        self.assertContains(response, "Ana Souza")
        self.assertNotContains(response, self.profile.email)
        self.assertNotContains(response, novo_responsavel.email)
        self.assertContains(response, "Alterar responsável")
        self.assertContains(response, alteracao_url)

        response = self.client.post(
            alteracao_url,
            {"atribuido_para": responsavel_externo.pk},
        )
        self.assertRedirects(response, edit_url)
        item.refresh_from_db()
        self.assertEqual(item.atribuido_para, self.profile)

        response = self.client.post(
            alteracao_url,
            {"atribuido_para": novo_responsavel.pk},
            follow=True,
        )

        self.assertRedirects(response, edit_url)
        self.assertContains(response, "Chamado atribuído a Ana.")
        item.refresh_from_db()
        self.assertEqual(item.atribuido_para, novo_responsavel)
        self.assertTrue(
            item.historicos.filter(
                descricao_alteracao=(
                    "Responsável: de 'QA User' para 'Ana'."
                )
            ).exists()
        )

    def test_altera_situacao_pelo_kanban_e_registra_historico(self):
        item = self._criar_chamado()
        filtro = "?prioridade=4"

        response = self.client.post(
            reverse("alterar_status_chamado", args=[item.pk]),
            {"status": "4", "next": f"{reverse('kanban_chamados')}{filtro}"},
        )

        self.assertRedirects(
            response,
            f"{reverse('kanban_chamados')}{filtro}",
        )
        item.refresh_from_db()
        self.assertEqual(item.status, 4)
        self.assertIsNotNone(item.data_conclusao)
        self.assertTrue(
            item.historicos.filter(
                descricao_alteracao=(
                    "Situação: de 'Aberto' para 'Concluído'."
                )
            ).exists()
        )

        self.client.post(
            reverse("alterar_status_chamado", args=[item.pk]),
            {"status": "2"},
        )
        item.refresh_from_db()
        self.assertEqual(item.status, 2)
        self.assertIsNone(item.data_conclusao)

    def test_alteracao_de_situacao_rejeita_valor_invalido_e_chamado_de_outro_time(self):
        item = self._criar_chamado()

        response = self.client.post(
            reverse("alterar_status_chamado", args=[item.pk]),
            {"status": "999"},
        )

        self.assertRedirects(response, reverse("kanban_chamados"))
        item.refresh_from_db()
        self.assertEqual(item.status, 1)
        self.assertFalse(item.historicos.exists())

        outro_time = Time.objects.create(
            codigo="time-situacao-fora",
            nome="Outro time",
        )
        outra_classificacao = grupo.objects.create(
            codigo="grupo-situacao-fora",
            nome="Outro grupo",
            descricao="Outro time",
            time=outro_time,
        )
        outro_subgrupo = subgrupo.objects.create(
            codigo="subgrupo-situacao-fora",
            nome="Outro subgrupo",
            descricao="Outro time",
            grupo=outra_classificacao,
        )
        outro_perfil = usuario.objects.create(
            codigo="perfil-situacao-fora",
            nome="Outro usuário",
            email="situacao-fora@example.com",
            time=outro_time,
        )
        chamado_externo = chamado.objects.create(
            codigo="chamado-situacao-fora",
            titulo="Chamado externo",
            descricao="Não deve ser alterado",
            criado_por=outro_perfil,
            atribuido_para=outro_perfil,
            data_previsao="2026-12-01T10:30:00+00:00",
            grupo=outra_classificacao,
            subgrupo=outro_subgrupo,
            acao=self.acao,
        )

        response = self.client.post(
            reverse("alterar_status_chamado", args=[chamado_externo.pk]),
            {"status": "4"},
        )

        self.assertEqual(response.status_code, 404)
        chamado_externo.refresh_from_db()
        self.assertEqual(chamado_externo.status, 1)

    def test_adiciona_evento_manual_ao_historico(self):
        item = self._criar_chamado()

        response = self.client.post(
            reverse("incluir_evento_chamado", args=[item.pk]),
            {"descricao_alteracao": "Contato realizado com o solicitante."},
        )

        self.assertRedirects(response, reverse("editar_chamado", args=[item.pk]))
        self.assertTrue(
            item.historicos.filter(
                descricao_alteracao=(
                    "Evento adicionado: Contato realizado com o solicitante."
                )
            ).exists()
        )
        response = self.client.get(reverse("editar_chamado", args=[item.pk]))
        self.assertContains(response, "Incluir evento")
        self.assertContains(response, "Contato realizado com o solicitante.")

    def test_anexa_e_baixa_evidencia_de_caso_de_teste(self):
        item = self._criar_chamado()
        plano = planoteste.objects.create(
            codigo="plano-evidencia",
            chamado=item,
            criado_por=self.profile,
            nome="Teste de autenticação",
            objetivo="Confirmar autenticação",
            escopo="Validar login",
            time=self.time,
        )
        caso = casoteste.objects.create(
            codigo="caso-evidencia",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Login com sucesso",
            descricao="Usar credenciais válidas",
            resultado_esperado="Acesso permitido",
        )

        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse(
                        "adicionar_evidencia_teste",
                        args=[plano.pk, caso.pk],
                    ),
                    {
                        f"evidencia-{caso.pk}-descricao": "Log da execução",
                        f"evidencia-{caso.pk}-arquivo": [
                            SimpleUploadedFile(
                                "captura-1.png",
                                b"imagem 1",
                                content_type="image/png",
                            ),
                            SimpleUploadedFile(
                                "captura-2.png",
                                b"imagem 2",
                                content_type="image/png",
                            ),
                        ],
                    },
                )

                arquivos = list(
                    evidencia.objects.filter(caso_teste=caso).order_by("arquivo")
                )
                self.assertRedirects(
                    response,
                    reverse("casos_teste", args=[plano.pk]),
                )
                self.assertEqual(len(arquivos), 2)
                self.assertTrue(
                    all(arquivo.criado_por == self.profile for arquivo in arquivos)
                )

                for arquivo, conteudo in zip(
                    arquivos,
                    (b"imagem 1", b"imagem 2"),
                ):
                    response = self.client.get(
                        reverse(
                            "baixar_evidencia_teste",
                            args=[plano.pk, caso.pk, arquivo.pk],
                        )
                    )
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(
                        b"".join(response.streaming_content),
                        conteudo,
                    )

                response = self.client.get(reverse("casos_teste", args=[plano.pk]))
                self.assertContains(
                    response,
                    "<strong>Log da execução</strong>",
                    count=2,
                )
                for arquivo in arquivos:
                    self.assertContains(
                        response,
                        reverse(
                            "baixar_evidencia_teste",
                            args=[plano.pk, caso.pk, arquivo.pk],
                        ),
                    )
                    self.assertContains(
                        response,
                        reverse(
                            "excluir_evidencia_teste",
                            args=[plano.pk, caso.pk, arquivo.pk],
                        ),
                    )
                self.assertContains(
                    response,
                    "multiple required",
                )
                self.assertContains(response, 'class="evidence-image-preview"')
                self.assertContains(response, "?inline=1")

                response = self.client.get(
                    reverse(
                        "baixar_evidencia_teste",
                        args=[plano.pk, caso.pk, arquivos[0].pk],
                    ),
                    {"inline": "1"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(
                    response["Content-Disposition"].startswith("inline;")
                )
                self.assertEqual(
                    b"".join(response.streaming_content),
                    b"imagem 1",
                )
                response.close()

                arquivo_excluido = arquivos[0]
                caminho_excluido = Path(arquivo_excluido.arquivo.path)
                url_exclusao = reverse(
                    "excluir_evidencia_teste",
                    args=[plano.pk, caso.pk, arquivo_excluido.pk],
                )
                response = self.client.get(url_exclusao)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Excluir imagem anexada")
                self.assertTrue(
                    evidencia.objects.filter(pk=arquivo_excluido.pk).exists()
                )

                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(url_exclusao)

                self.assertRedirects(
                    response,
                    reverse("casos_teste", args=[plano.pk]),
                )
                self.assertFalse(
                    evidencia.objects.filter(pk=arquivo_excluido.pk).exists()
                )
                self.assertFalse(caminho_excluido.exists())
                self.assertTrue(
                    evidencia.objects.filter(pk=arquivos[1].pk).exists()
                )

    def test_exclusao_de_caso_pede_confirmacao_e_remove_evidencias(self):
        item = self._criar_chamado()
        plano = planoteste.objects.create(
            codigo="plano-excluir-caso",
            chamado=item,
            criado_por=self.profile,
            nome="Plano de regressão",
            objetivo="Confirmar remoção",
            escopo="Caso com evidência",
            time=self.time,
        )
        caso = casoteste.objects.create(
            codigo="caso-excluir",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Caso a excluir",
            descricao="Passos do caso",
            resultado_esperado="Resultado esperado",
        )
        url = reverse("excluir_caso_teste", args=[plano.pk, caso.pk])

        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                arquivo = evidencia.objects.create(
                    codigo="evidencia-excluir-caso",
                    caso_teste=caso,
                    criado_por=self.profile,
                    descricao="Evidência vinculada",
                    arquivo=SimpleUploadedFile(
                        "resultado.txt",
                        b"resultado",
                        content_type="text/plain",
                    ),
                )
                caminho_arquivo = Path(arquivo.arquivo.path)
                self.assertTrue(caminho_arquivo.exists())

                response = self.client.get(
                    reverse("casos_teste", args=[plano.pk])
                )
                self.assertContains(
                    response,
                    reverse(
                        "excluir_caso_teste",
                        args=[plano.pk, caso.pk],
                    ),
                )

                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Excluir caso de teste")
                self.assertContains(response, "evidências anexadas")
                self.assertTrue(casoteste.objects.filter(pk=caso.pk).exists())

                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(url)

                self.assertRedirects(
                    response,
                    reverse("casos_teste", args=[plano.pk]),
                )
                self.assertFalse(casoteste.objects.filter(pk=caso.pk).exists())
                self.assertFalse(
                    evidencia.objects.filter(pk=arquivo.pk).exists()
                )
                self.assertFalse(caminho_arquivo.exists())

    def test_cria_plano_e_caso_e_permite_registrar_resultado(self):
        build_item = build.objects.create(
            codigo="build-fluxo-caso",
            versao=self.versao,
            nome="2.0.0-rc1",
            descricao="Candidato de versão",
        )
        item = self._criar_chamado(
            versao=self.versao,
            build=build_item,
        )
        response = self.client.get(
            reverse("planos_teste_chamado", args=[item.pk])
        )
        self.assertContains(response, "Objetivo")
        self.assertContains(response, "Escopo (caso de uso)")

        response = self.client.post(
            reverse("planos_teste_chamado", args=[item.pk]),
            {
                "nome": "Regressão de login",
                "objetivo": "Confirmar autenticação",
                "escopo": "Login com credenciais válidas e inválidas",
            },
        )

        plano = planoteste.objects.get(chamado=item)
        self.assertRedirects(response, reverse("casos_teste", args=[plano.pk]))
        self.assertEqual(plano.criado_por, self.profile)
        self.assertEqual(plano.time, self.time)
        self.assertEqual(plano.objetivo, "Confirmar autenticação")
        self.assertEqual(
            plano.escopo,
            "Login com credenciais válidas e inválidas",
        )
        casos_url = reverse("casos_teste", args=[plano.pk])
        response = self.client.get(casos_url)
        self.assertContains(response, "Adicionar caso de teste")
        self.assertContains(response, "Casos do plano")
        self.assertNotContains(response, 'name="resultado_esperado"')

        response = self.client.get(casos_url, {"aba": "novo"})
        self.assertContains(response, "Novo caso")
        self.assertNotContains(response, 'name="resultado_obtido"')
        response = self.client.get(
            reverse("planos_teste_chamado", args=[item.pk])
        )
        self.assertContains(response, "Confirmar autenticação")
        self.assertContains(response, "Login com credenciais válidas e inválidas")
        self.assertContains(
            response,
            reverse("editar_plano_teste", args=[plano.pk]),
        )

        response = self.client.get(
            reverse("editar_plano_teste", args=[plano.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Editar plano")
        self.assertContains(response, "Login com credenciais válidas e inválidas")
        response = self.client.post(
            reverse("editar_plano_teste", args=[plano.pk]),
            {
                "nome": "Regressão completa",
                "objetivo": "Validar autenticação e recuperação",
                "escopo": "Login, logout e recuperação de acesso",
            },
        )
        self.assertRedirects(
            response,
            reverse("planos_teste_chamado", args=[item.pk]),
        )
        plano.refresh_from_db()
        self.assertEqual(plano.nome, "Regressão completa")
        self.assertEqual(
            plano.objetivo,
            "Validar autenticação e recuperação",
        )
        self.assertEqual(
            plano.escopo,
            "Login, logout e recuperação de acesso",
        )

        response = self.client.post(
            reverse("casos_teste", args=[plano.pk]),
            {
                "nome": "Login válido",
                "descricao": "Informar usuário e senha válidos.",
                "resultado_esperado": "Acesso permitido.",
            },
        )
        caso = casoteste.objects.get(plano_teste=plano)
        self.assertRedirects(response, reverse("casos_teste", args=[plano.pk]))
        self.assertEqual(caso.status, casoteste.STATUS_PENDENTE)

        response = self.client.post(
            reverse(
                "registrar_execucao_teste",
                args=[plano.pk, caso.pk],
            ),
            {
                f"execucao-{caso.pk}-resultado_obtido": "Acesso permitido.",
                f"execucao-{caso.pk}-status": casoteste.STATUS_APROVADO,
                f"execucao-{caso.pk}-observacao": "",
            },
        )
        self.assertRedirects(response, reverse("casos_teste", args=[plano.pk]))
        caso.refresh_from_db()
        self.assertEqual(caso.resultado_obtido, "Acesso permitido.")
        self.assertEqual(caso.status, casoteste.STATUS_APROVADO)
        execucao = ExecucaoTeste.objects.get(caso_teste=caso, build=build_item)
        self.assertEqual(execucao.executado_por, self.profile)

    def test_reprovar_caso_exige_justificativa_e_coloca_chamado_em_retorno(self):
        build_item = build.objects.create(
            codigo="build-reprova-caso",
            versao=self.versao,
            nome="2.0.0-rc2",
        )
        item = self._criar_chamado(
            versao=self.versao,
            build=build_item,
            status=4,
            data_conclusao=timezone.now(),
        )
        plano = planoteste.objects.create(
            codigo="plano-reprova-caso",
            chamado=item,
            criado_por=self.profile,
            nome="Plano de regressão",
            objetivo="Validar login",
            escopo="Login válido",
            time=self.time,
        )
        caso = casoteste.objects.create(
            codigo="caso-reprova",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Login inválido",
            descricao="Informar senha inválida.",
            resultado_esperado="Acesso negado.",
        )
        execucao_url = reverse(
            "registrar_execucao_teste",
            args=[plano.pk, caso.pk],
        )
        prefixo = f"execucao-{caso.pk}-"
        dados_execucao = {
            f"{prefixo}resultado_obtido": "O sistema permitiu o acesso.",
            f"{prefixo}status": casoteste.STATUS_APROVADO_COM_RESSALVAS,
            f"{prefixo}observacao": "",
        }

        response = self.client.post(execucao_url, dados_execucao)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Informe a observação ou justificativa")
        caso.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(caso.status, casoteste.STATUS_PENDENTE)
        self.assertEqual(item.status, 4)

        dados_execucao[f"{prefixo}observacao"] = (
            "Validar mensagem exibida ao usuário."
        )
        response = self.client.post(execucao_url, dados_execucao)

        self.assertRedirects(response, reverse("casos_teste", args=[plano.pk]))
        caso.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(
            caso.status,
            casoteste.STATUS_APROVADO_COM_RESSALVAS,
        )
        self.assertEqual(
            caso.observacao,
            "Validar mensagem exibida ao usuário.",
        )
        self.assertEqual(item.status, 4)

        dados_execucao[f"{prefixo}status"] = casoteste.STATUS_REPROVADO
        dados_execucao[f"{prefixo}observacao"] = ""
        response = self.client.post(execucao_url, dados_execucao)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Informe a observação ou justificativa")
        self.assertEqual(item.status, 4)

        dados_execucao[f"{prefixo}observacao"] = (
            "A autenticação aceitou uma senha inválida."
        )
        response = self.client.post(execucao_url, dados_execucao)

        self.assertRedirects(response, reverse("casos_teste", args=[plano.pk]))
        caso.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(caso.status, casoteste.STATUS_REPROVADO)
        self.assertEqual(
            caso.observacao,
            "A autenticação aceitou uma senha inválida.",
        )
        self.assertEqual(item.status, 3)
        self.assertIsNone(item.data_conclusao)
        self.assertTrue(
            item.historicos.filter(
                descricao_alteracao__contains=(
                    "Justificativa: A autenticação aceitou uma senha inválida."
                )
            ).exists()
        )
        self.assertTrue(
            ExecucaoTeste.objects.filter(
                caso_teste=caso,
                build=build_item,
                status=casoteste.STATUS_REPROVADO,
            ).exists()
        )

    def test_chamado_permite_selecionar_plano_e_caso_de_teste(self):
        item = self._criar_chamado()
        plano = planoteste.objects.create(
            codigo="plano-seletor",
            chamado=item,
            criado_por=self.profile,
            nome="Plano de regressão",
            objetivo="Confirmar autenticação",
            escopo="Login com usuário e senha válidos",
            time=self.time,
        )
        caso = casoteste.objects.create(
            codigo="caso-seletor",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Login com usuário válido",
            descricao="Informar credenciais corretas",
            resultado_esperado="Acesso permitido",
        )
        response = self.client.post(
            reverse("planos_teste_chamado", args=[item.pk]),
            {
                "nome": "Plano de recuperação",
                "objetivo": "Validar recuperação de acesso",
                "escopo": "Recuperar senha por e-mail",
            },
        )
        plano_adicional = planoteste.objects.get(nome="Plano de recuperação")
        self.assertRedirects(
            response,
            reverse("casos_teste", args=[plano_adicional.pk]),
        )
        caso_adicional = casoteste.objects.create(
            codigo="caso-seletor-adicional",
            plano_teste=plano,
            criado_por=self.profile,
            nome="Login com senha inválida",
            descricao="Informar uma senha inválida",
            resultado_esperado="Acesso negado",
        )
        caso_outro_plano = casoteste.objects.create(
            codigo="caso-seletor-outro-plano",
            plano_teste=plano_adicional,
            criado_por=self.profile,
            nome="Recuperação por e-mail",
            descricao="Solicitar redefinição de senha",
            resultado_esperado="E-mail de recuperação enviado",
        )

        response = self.client.get(reverse("editar_chamado", args=[item.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["planos"].count(), 2)
        self.assertContains(response, 'data-test-plan')
        self.assertContains(response, 'data-test-case')
        self.assertContains(response, "Plano de regressão")
        self.assertContains(response, "Plano de recuperação")
        self.assertContains(response, "Login com usuário válido")
        self.assertContains(response, "Login com senha inválida")
        self.assertContains(response, "Recuperação por e-mail")
        self.assertContains(
            response,
            reverse("casos_teste", args=[plano.pk]),
        )
        self.assertContains(
            response,
            reverse("editar_caso_teste", args=[plano.pk, caso.pk]),
        )
        self.assertContains(
            response,
            reverse("editar_caso_teste", args=[plano.pk, caso_adicional.pk]),
        )
        self.assertContains(
            response,
            reverse(
                "editar_caso_teste",
                args=[plano_adicional.pk, caso_outro_plano.pk],
            ),
        )
        self.assertEqual(plano.casos_teste.count(), 2)
        self.assertEqual(plano_adicional.casos_teste.count(), 1)

        response = self.client.get(reverse("casos_teste", args=[plano.pk]))
        self.assertContains(response, "Login com usuário válido")
        self.assertContains(response, "Login com senha inválida")
        self.assertNotContains(response, "Recuperação por e-mail")

    def test_telas_de_cadastro_listam_registros_e_acoes(self):
        modulo_qa = module.objects.create(
            codigo="modulo-lista",
            nome="Portal de QA",
            descricao="Aplicação de qualidade",
            time=self.time,
        )
        subgrupo_qa = subgrupo.objects.create(
            codigo="subgrupo-lista",
            nome="Acesso",
            descricao="Permissões",
            grupo=self.classificacao,
        )
        acao_qa = acao.objects.create(
            codigo="acao-lista",
            nome="Investigar",
            descricao="Investigar ocorrência",
        )

        pages = (
            ("cadastro_time", "Time QA", "editar_time", "excluir_time", self.time.pk),
            (
                "cadastro_projeto",
                "Portal QA",
                "editar_projeto",
                "excluir_projeto",
                projeto.objects.create(codigo="projeto-lista", nome="Portal QA").pk,
            ),
            ("cadastro_modulo", modulo_qa.nome, "editar_modulo", "excluir_modulo", modulo_qa.pk),
            (
                "cadastro_classificacao",
                self.classificacao.nome,
                "editar_classificacao",
                "excluir_classificacao",
                self.classificacao.pk,
            ),
            ("cadastro_acao", acao_qa.nome, "editar_acao", "excluir_acao", acao_qa.pk),
            (
                "cadastro_subgrupo",
                subgrupo_qa.nome,
                "editar_subgrupo",
                "excluir_subgrupo",
                subgrupo_qa.pk,
            ),
        )

        for list_route, name, edit_route, delete_route, codigo in pages:
            with self.subTest(page=list_route):
                response = self.client.get(reverse(list_route))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, name)
                self.assertContains(response, reverse(edit_route, args=[codigo]))
                self.assertContains(response, reverse(delete_route, args=[codigo]))

    def test_edita_registro_e_exclui_somente_apos_confirmacao(self):
        item = acao.objects.create(
            codigo="acao-alterar",
            nome="Investigar",
            descricao="Descrição inicial",
        )

        response = self.client.post(
            reverse("editar_acao", args=[item.pk]),
            {"nome": "Corrigir", "descricao": "Descrição atualizada"},
        )
        self.assertRedirects(response, reverse("cadastro_acao"))
        item.refresh_from_db()
        self.assertEqual(item.nome, "Corrigir")

        response = self.client.get(reverse("excluir_acao", args=[item.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Esta ação é permanente")
        self.assertTrue(acao.objects.filter(pk=item.pk).exists())

        response = self.client.post(reverse("excluir_acao", args=[item.pk]))
        self.assertRedirects(response, reverse("cadastro_acao"))
        self.assertFalse(acao.objects.filter(pk=item.pk).exists())

    def test_exclusao_de_classificacao_avisa_e_remove_subgrupos_vinculados(self):
        filho = subgrupo.objects.create(
            codigo="subgrupo-cascata",
            nome="Acesso",
            descricao="Permissões",
            grupo=self.classificacao,
        )

        response = self.client.get(
            reverse("excluir_classificacao", args=[self.classificacao.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Registros que dependem deste cadastro")
        self.assertTrue(grupo.objects.filter(pk=self.classificacao.pk).exists())

        response = self.client.post(
            reverse("excluir_classificacao", args=[self.classificacao.pk])
        )
        self.assertRedirects(response, reverse("cadastro_classificacao"))
        self.assertFalse(grupo.objects.filter(pk=self.classificacao.pk).exists())
        self.assertFalse(subgrupo.objects.filter(pk=filho.pk).exists())
