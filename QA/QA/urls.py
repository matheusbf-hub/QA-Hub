"""
URL configuration for QA project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from Core.forms import LoginForm
from Core import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='usuario/login.html',
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name='login',
    ),
    path('cadastro/', views.cadastro_usuario, name='cadastro_usuario'),
    path('perfil/', views.editar_perfil, name='editar_perfil'),
    path('chamados/', views.kanban_chamados, name='kanban_chamados'),
    path('chamados/novo/', views.novo_chamado, name='novo_chamado'),
    path(
        'chamados/<str:codigo>/editar/',
        views.editar_chamado,
        name='editar_chamado',
    ),
    path(
        'chamados/<str:codigo>/situacao/',
        views.alterar_status_chamado,
        name='alterar_status_chamado',
    ),
    path(
        'chamados/<str:codigo>/responsavel/',
        views.alterar_responsavel_chamado,
        name='alterar_responsavel_chamado',
    ),
    path(
        'chamados/<str:codigo>/excluir/',
        views.excluir_chamado,
        name='excluir_chamado',
    ),
    path(
        'chamados/<str:codigo>/eventos/',
        views.incluir_evento_chamado,
        name='incluir_evento_chamado',
    ),
    path(
        'chamados/<str:codigo>/planos/',
        views.planos_teste_chamado,
        name='planos_teste_chamado',
    ),
    path(
        'planos/<str:plano_codigo>/editar/',
        views.editar_plano_teste,
        name='editar_plano_teste',
    ),
    path(
        'planos/<str:plano_codigo>/excluir/',
        views.excluir_plano_teste,
        name='excluir_plano_teste',
    ),
    path(
        'planos/<str:plano_codigo>/casos/',
        views.casos_teste,
        name='casos_teste',
    ),
    path(
        'planos/<str:plano_codigo>/casos/<str:caso_codigo>/editar/',
        views.casos_teste,
        name='editar_caso_teste',
    ),
    path(
        'planos/<str:plano_codigo>/casos/<str:caso_codigo>/execucoes/',
        views.registrar_execucao_teste,
        name='registrar_execucao_teste',
    ),
    path(
        'planos/<str:plano_codigo>/casos/<str:caso_codigo>/excluir/',
        views.excluir_caso_teste,
        name='excluir_caso_teste',
    ),
    path(
        'planos/<str:plano_codigo>/casos/<str:caso_codigo>/evidencias/',
        views.adicionar_evidencia_teste,
        name='adicionar_evidencia_teste',
    ),
    path(
        'planos/<str:plano_codigo>/casos/<str:caso_codigo>/evidencias/<str:evidencia_codigo>/download/',
        views.baixar_evidencia_teste,
        name='baixar_evidencia_teste',
    ),
    path(
        'planos/<str:plano_codigo>/casos/<str:caso_codigo>/evidencias/<str:evidencia_codigo>/excluir/',
        views.excluir_evidencia_teste,
        name='excluir_evidencia_teste',
    ),
    path('cadastros/times/', views.cadastro_time, name='cadastro_time'),
    path(
        'cadastros/times/<str:codigo>/editar/',
        views.editar_time,
        name='editar_time',
    ),
    path(
        'cadastros/times/<str:codigo>/excluir/',
        views.excluir_time,
        name='excluir_time',
    ),
    path('cadastros/projetos/', views.cadastro_projeto, name='cadastro_projeto'),
    path(
        'cadastros/projetos/<str:codigo>/editar/',
        views.editar_projeto,
        name='editar_projeto',
    ),
    path(
        'cadastros/projetos/<str:codigo>/excluir/',
        views.excluir_projeto,
        name='excluir_projeto',
    ),
    path('cadastros/modulos/', views.cadastro_modulo, name='cadastro_modulo'),
    path(
        'cadastros/modulos/<str:codigo>/editar/',
        views.editar_modulo,
        name='editar_modulo',
    ),
    path(
        'cadastros/modulos/<str:codigo>/excluir/',
        views.excluir_modulo,
        name='excluir_modulo',
    ),
    path('cadastros/versoes/', views.cadastro_versao, name='cadastro_versao'),
    path(
        'cadastros/versoes/<str:codigo>/editar/',
        views.editar_versao,
        name='editar_versao',
    ),
    path(
        'cadastros/versoes/<str:versao_codigo>/builds/',
        views.gerenciar_builds,
        name='gerenciar_builds',
    ),
    path(
        'cadastros/versoes/<str:versao_codigo>/builds/<str:build_codigo>/editar/',
        views.gerenciar_builds,
        name='editar_build',
    ),
    path(
        'cadastros/versoes/<str:versao_codigo>/builds/<str:build_codigo>/excluir/',
        views.excluir_build,
        name='excluir_build',
    ),
    path(
        'cadastros/versoes/<str:codigo>/excluir/',
        views.excluir_versao,
        name='excluir_versao',
    ),
    path(
        'relatorios/qualidade-versao/',
        views.relatorio_qualidade_versao,
        name='relatorio_qualidade_versao',
    ),
    path(
        'cadastros/grupos/',
        views.cadastro_classificacao,
        name='cadastro_classificacao',
    ),
    path(
        'cadastros/classificacoes/',
        views.cadastro_classificacao,
        name='legacy_cadastro_classificacao',
    ),
    path(
        'cadastros/grupos/<str:codigo>/editar/',
        views.editar_classificacao,
        name='editar_classificacao',
    ),
    path(
        'cadastros/classificacoes/<str:codigo>/editar/',
        views.editar_classificacao,
        name='legacy_editar_classificacao',
    ),
    path(
        'cadastros/grupos/<str:codigo>/excluir/',
        views.excluir_classificacao,
        name='excluir_classificacao',
    ),
    path(
        'cadastros/classificacoes/<str:codigo>/excluir/',
        views.excluir_classificacao,
        name='legacy_excluir_classificacao',
    ),
    path('cadastros/acoes/', views.cadastro_acao, name='cadastro_acao'),
    path(
        'cadastros/acoes/<str:codigo>/editar/',
        views.editar_acao,
        name='editar_acao',
    ),
    path(
        'cadastros/acoes/<str:codigo>/excluir/',
        views.excluir_acao,
        name='excluir_acao',
    ),
    path('cadastros/subgrupos/', views.cadastro_subgrupo, name='cadastro_subgrupo'),
    path(
        'cadastros/subgrupos/<str:codigo>/editar/',
        views.editar_subgrupo,
        name='editar_subgrupo',
    ),
    path(
        'cadastros/subgrupos/<str:codigo>/excluir/',
        views.excluir_subgrupo,
        name='excluir_subgrupo',
    ),
    path(
        'sair/',
        auth_views.LogoutView.as_view(next_page='login'),
        name='logout',
    ),
]
