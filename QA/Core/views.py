import uuid
from datetime import timedelta
from pathlib import Path

from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from .forms import (
    AcaoForm,
    BuildForm,
    CadastroUsuarioForm,
    CasoTesteForm,
    ChamadoForm,
    ClassificacaoForm,
    EvidenciaTesteForm,
    ExecucaoTesteForm,
    EventoChamadoForm,
    ModuloForm,
    PerfilPasswordChangeForm,
    PerfilUsuarioForm,
    PlanoTesteForm,
    ProjetoForm,
    ResponsavelChamadoForm,
    SubgrupoForm,
    TimeForm,
    VersaoForm,
)
from .models import (
    Time,
    acao,
    build,
    chamado,
    casoteste,
    comentario,
    ExecucaoTeste,
    evidencia,
    grupo,
    historico,
    module,
    planoteste,
    projeto,
    subgrupo,
    usuario,
    versao,
)


def cadastro_usuario(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = CadastroUsuarioForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save(commit=False)
            user.first_name = form.cleaned_data["nome"]
            user.email = form.cleaned_data["email"]
            user.save()
            usuario.objects.create(
                codigo=uuid.uuid4().hex,
                nome=form.cleaned_data["nome"],
                email=form.cleaned_data["email"],
                auth_user=user,
                time=form.cleaned_data["time"],
            )

        login(request, user)
        return redirect("home")

    return render(
        request,
        "usuario/cadastro_usuario.html",
        {"form": form, "time_form": TimeForm()},
    )


def cadastro_time(request):
    form = TimeForm(request.POST or None)
    is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"

    if request.method == "POST":
        if form.is_valid():
            time = form.save(commit=False)
            time.codigo = uuid.uuid4().hex
            time.save()
            if is_ajax:
                return JsonResponse(
                    {
                        "success": True,
                        "time": {"codigo": time.pk, "nome": time.nome},
                    },
                    status=201,
                )
            messages.success(request, f'Time "{time.nome}" cadastrado com sucesso.')
            return redirect("cadastro_time")

        if is_ajax:
            errors = {
                field: [error["message"] for error in error_list]
                for field, error_list in form.errors.get_json_data().items()
            }
            return JsonResponse({"success": False, "errors": errors}, status=400)

    return render(
        request,
        "cadastros/time.html",
        {
            "form": form,
            "registros": Time.objects.order_by("nome"),
            "editando": False,
            "pode_gerenciar": request.user.is_authenticated,
        },
    )


def _perfil_usuario(request):
    profile = usuario.objects.filter(auth_user=request.user).select_related(
        "time"
    ).first()
    if profile is None:
        profile = usuario.objects.filter(
            email__iexact=request.user.email
        ).select_related("time").first()
    return profile


def _sem_perfil(request):
    messages.error(
        request,
        "Sua conta não está vinculada a um usuário e time do QA Hub.",
    )
    return redirect("home")


@login_required
def editar_perfil(request):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    active_tab = request.GET.get("aba", "dados")
    if active_tab not in {"dados", "senha"}:
        active_tab = "dados"

    form = PerfilUsuarioForm(instance=profile, auth_user=request.user)
    password_form = PerfilPasswordChangeForm(request.user)
    if request.method == "POST":
        if request.POST.get("action") == "password":
            active_tab = "senha"
            password_form = PerfilPasswordChangeForm(
                request.user,
                request.POST,
            )
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Senha atualizada com sucesso.")
                return redirect(f"{reverse('editar_perfil')}?aba=senha")
        else:
            active_tab = "dados"
            form = PerfilUsuarioForm(
                request.POST,
                instance=profile,
                auth_user=request.user,
            )
            if form.is_valid():
                with transaction.atomic():
                    profile = form.save(commit=False)
                    user = request.user
                    user.username = form.cleaned_data["username"]
                    user.first_name = form.cleaned_data["nome"]
                    user.last_name = form.cleaned_data["sobrenome"] or ""
                    user.email = form.cleaned_data["email"]
                    user.save(
                        update_fields=[
                            "username",
                            "first_name",
                            "last_name",
                            "email",
                        ]
                    )
                    profile.save()
                messages.success(request, "Dados do perfil atualizados.")
                return redirect("editar_perfil")

    return render(
        request,
        "usuario/editar_perfil.html",
        {
            "form": form,
            "password_form": password_form,
            "active_tab": active_tab,
        },
    )


def _valor_historico(campo, valor):
    if valor is None:
        return "Não informado"
    if campo == "status":
        return dict(chamado.status_choices)[valor]
    if campo == "prioridade":
        return dict(chamado.prioridade_choices)[valor]
    if campo == "impacto":
        return dict(chamado.impacto_choices)[valor]
    if campo in {
        "grupo",
        "subgrupo",
        "acao",
        "atribuido_para",
        "modulo",
        "versao",
        "build",
        "projeto",
    }:
        return valor.nome
    if hasattr(valor, "strftime"):
        return timezone.localtime(valor).strftime("%d/%m/%Y %H:%M")
    return str(valor)


@login_required
def kanban_chamados(request):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    chamados_do_time = chamado.objects.filter(grupo__time=profile.time)
    projetos = list(projeto.objects.order_by("nome"))
    versoes = list(
        versao.objects.filter(time=profile.time)
        .order_by("-data_lancamento", "nome")
    )
    filtro_projeto = request.GET.get("projeto", "")
    filtro_prioridade = request.GET.get("prioridade", "")
    filtro_versao = request.GET.get("versao", "")
    filtro_invalido = False

    chamados_filtrados = chamados_do_time
    if filtro_projeto == "sem-projeto":
        chamados_filtrados = chamados_filtrados.filter(projeto__isnull=True)
    elif filtro_projeto:
        projeto_selecionado = next(
            (item for item in projetos if item.pk == filtro_projeto),
            None,
        )
        if projeto_selecionado is None:
            filtro_invalido = True
            chamados_filtrados = chamados_filtrados.none()
        else:
            chamados_filtrados = chamados_filtrados.filter(
                projeto=projeto_selecionado
            )

    prioridades_validas = {
        str(valor) for valor, _ in chamado.prioridade_choices
    }
    if filtro_prioridade:
        if filtro_prioridade not in prioridades_validas:
            filtro_invalido = True
            chamados_filtrados = chamados_filtrados.none()
        else:
            chamados_filtrados = chamados_filtrados.filter(
                prioridade=int(filtro_prioridade)
            )

    if filtro_versao == "sem-versao":
        chamados_filtrados = chamados_filtrados.filter(versao__isnull=True)
    elif filtro_versao:
        versao_selecionada = next(
            (item for item in versoes if item.pk == filtro_versao),
            None,
        )
        if versao_selecionada is None:
            filtro_invalido = True
            chamados_filtrados = chamados_filtrados.none()
        else:
            chamados_filtrados = chamados_filtrados.filter(
                versao=versao_selecionada
            )

    registros = list(
        chamados_filtrados
        .select_related(
            "criado_por",
            "atribuido_para",
            "grupo",
            "subgrupo",
            "acao",
            "modulo",
            "versao",
            "build",
            "projeto",
        )
        .prefetch_related("planos_teste")
        .order_by("-data_criacao")
    )

    colunas = [
        {
            "valor": valor,
            "nome": nome,
            "chamados": [item for item in registros if item.status == valor],
        }
        for valor, nome in chamado.status_choices
    ]
    projeto_selecionado = next(
        (item for item in projetos if item.pk == filtro_projeto),
        None,
    )
    if filtro_projeto == "sem-projeto":
        nome_quadro = "Sem projeto"
    elif projeto_selecionado is not None:
        nome_quadro = projeto_selecionado.nome
    else:
        nome_quadro = "Todos os projetos"

    return render(
        request,
        "chamado/kamban.html",
        {
            "colunas": colunas,
            "nome_quadro": nome_quadro,
            "total_chamados": len(registros),
            "projetos": projetos,
            "versoes": versoes,
            "status_choices": chamado.status_choices,
            "filtro_projeto": filtro_projeto,
            "filtro_prioridade": filtro_prioridade,
            "filtro_versao": filtro_versao,
            "prioridades": chamado.prioridade_choices,
            "filtro_invalido": filtro_invalido,
        },
    )


@login_required
def novo_chamado(request):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    form = ChamadoForm(request.POST or None, perfil=profile)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = form.save(commit=False)
            item.codigo = uuid.uuid4().hex
            item.criado_por = profile
            item.status = 1
            item.save()
            historico.objects.create(
                codigo=uuid.uuid4().hex,
                chamado=item,
                descricao_alteracao="Chamado criado.",
            )
        messages.success(request, "Chamado criado. Agora você pode gerar o plano de teste.")
        return redirect("editar_chamado", codigo=item.pk)

    return render(request, "chamado/novo_chamado.html", {"form": form})


@login_required
def editar_chamado(request, codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    item = get_object_or_404(
        chamado.objects.select_related(
            "grupo",
            "subgrupo",
            "acao",
            "atribuido_para",
            "modulo",
            "versao",
            "build",
            "projeto",
        ),
        pk=codigo,
        grupo__time=profile.time,
    )
    status_anterior = item.status
    campos = (
        ("titulo", "Título"),
        ("descricao", "Descrição"),
        ("data_previsao", "Previsão"),
        ("projeto", "Projeto"),
        ("modulo", "Módulo"),
        ("versao", "Versão"),
        ("build", "Build"),
        ("grupo", "Grupo"),
        ("subgrupo", "Subgrupo"),
        ("acao", "Ação"),
        ("prioridade", "Prioridade"),
        ("impacto", "Impacto"),
        ("atribuido_para", "Responsável"),
        ("status", "Situação"),
    )
    valores_anteriores = {
        campo: getattr(item, campo) for campo, _ in campos
    }
    form = ChamadoForm(
        request.POST or None,
        perfil=profile,
        incluir_status=True,
        instance=item,
    )
    if request.method == "POST" and form.is_valid():
        alteracoes = []
        for campo, rotulo in campos:
            anterior = valores_anteriores[campo]
            novo = form.cleaned_data[campo]
            chave_anterior = anterior.pk if hasattr(anterior, "pk") else anterior
            chave_nova = novo.pk if hasattr(novo, "pk") else novo
            if chave_anterior != chave_nova:
                alteracoes.append(
                    f"{rotulo}: de '{_valor_historico(campo, anterior)}' "
                    f"para '{_valor_historico(campo, novo)}'"
                )

        with transaction.atomic():
            item = form.save(commit=False)
            if item.status == 4 and status_anterior != 4:
                item.data_conclusao = timezone.now()
            elif item.status != 4:
                item.data_conclusao = None
            item.save()
            if alteracoes:
                historico.objects.create(
                    codigo=uuid.uuid4().hex,
                    chamado=item,
                    descricao_alteracao="Chamado atualizado: "
                    + "; ".join(alteracoes)
                    + ".",
                )
        messages.success(request, "Chamado atualizado com sucesso.")
        return redirect("editar_chamado", codigo=item.pk)

    planos = item.planos_teste.order_by("nome").prefetch_related("casos_teste")
    historicos = item.historicos.order_by("-data_alteracao", "-codigo")
    return render(
        request,
        "chamado/chamados.html",
        {
            "form": form,
            "chamado": item,
            "planos": planos,
            "historicos": historicos,
            "evento_form": EventoChamadoForm(),
            "status_choices": chamado.status_choices,
            "responsavel_form": ResponsavelChamadoForm(
                instance=item,
                perfil=profile,
            ),
        },
    )


@login_required
@require_POST
def alterar_responsavel_chamado(request, codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    item = get_object_or_404(
        chamado.objects.select_related("grupo", "atribuido_para"),
        pk=codigo,
        grupo__time=profile.time,
    )
    responsavel_anterior = item.atribuido_para
    form = ResponsavelChamadoForm(
        request.POST,
        instance=item,
        perfil=profile,
    )
    if form.is_valid():
        novo_responsavel = form.cleaned_data["atribuido_para"]
        if responsavel_anterior.pk == novo_responsavel.pk:
            messages.info(
                request,
                "O chamado já está atribuído a esse responsável.",
            )
        else:
            with transaction.atomic():
                item.atribuido_para = novo_responsavel
                item.save(update_fields=["atribuido_para"])
                historico.objects.create(
                    codigo=uuid.uuid4().hex,
                    chamado=item,
                    descricao_alteracao=(
                        "Responsável: de "
                        f"'{_valor_historico('atribuido_para', responsavel_anterior)}' "
                        "para "
                        f"'{_valor_historico('atribuido_para', novo_responsavel)}'."
                    ),
                )
            messages.success(
                request,
                "Chamado atribuído a "
                f"{_valor_historico('atribuido_para', novo_responsavel)}.",
            )
    else:
        for error in form.errors.get("atribuido_para", []):
            messages.error(request, str(error))
        for error in form.non_field_errors():
            messages.error(request, str(error))

    return redirect("editar_chamado", codigo=item.pk)


@login_required
@require_http_methods(["GET", "POST"])
def excluir_chamado(request, codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    item = get_object_or_404(
        chamado,
        pk=codigo,
        grupo__time=profile.time,
    )
    if request.method == "POST":
        titulo = item.titulo
        item.delete()
        messages.success(
            request,
            f'Chamado "{titulo}" e seus registros vinculados foram excluídos.',
        )
        return redirect("kanban_chamados")

    return render(
        request,
        "cadastros/confirmar_exclusao.html",
        {
            "registro": item,
            "nome_registro": item.titulo,
            "titulo_confirmacao": "Excluir chamado",
            "aviso_exclusao": (
                "Esta ação é permanente e também excluirá os planos de teste, "
                "casos, evidências e o histórico vinculados ao chamado."
            ),
            "texto_botao_exclusao": "Excluir chamado permanentemente",
            "voltar_url": reverse("kanban_chamados"),
        },
    )


@login_required
@require_POST
def alterar_status_chamado(request, codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    item = get_object_or_404(
        chamado.objects.select_related("grupo"),
        pk=codigo,
        grupo__time=profile.time,
    )
    status_selecionado = request.POST.get("status", "")
    status_validos = {
        str(valor): (valor, nome) for valor, nome in chamado.status_choices
    }

    if status_selecionado not in status_validos:
        messages.error(request, "Selecione uma situação válida para o chamado.")
    else:
        novo_status, nome_status = status_validos[status_selecionado]
        if novo_status == item.status:
            messages.info(request, "O chamado já está nessa situação.")
        else:
            nome_status_anterior = item.get_status_display()
            with transaction.atomic():
                item.status = novo_status
                if novo_status == 4:
                    item.data_conclusao = timezone.now()
                else:
                    item.data_conclusao = None
                item.save(update_fields=["status", "data_conclusao"])
                historico.objects.create(
                    codigo=uuid.uuid4().hex,
                    chamado=item,
                    descricao_alteracao=(
                        f"Situação: de '{nome_status_anterior}' "
                        f"para '{nome_status}'."
                    ),
                )
            messages.success(request, "Situação do chamado atualizada.")

    next_url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect("kanban_chamados")


@login_required
@require_POST
def incluir_evento_chamado(request, codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    item = get_object_or_404(
        chamado,
        pk=codigo,
        grupo__time=profile.time,
    )
    evento_form = EventoChamadoForm(request.POST)
    if evento_form.is_valid():
        evento = evento_form.save(commit=False)
        evento.codigo = uuid.uuid4().hex
        evento.chamado = item
        evento.descricao_alteracao = (
            f"Evento adicionado: {evento_form.cleaned_data['descricao_alteracao']}"
        )
        evento.save()
        messages.success(request, "Evento adicionado ao histórico do chamado.")
        return redirect("editar_chamado", codigo=item.pk)

    form = ChamadoForm(perfil=profile, incluir_status=True, instance=item)
    planos = item.planos_teste.order_by("nome").prefetch_related("casos_teste")
    historicos = item.historicos.order_by("-data_alteracao", "-codigo")
    return render(
        request,
        "chamado/chamados.html",
        {
            "form": form,
            "chamado": item,
            "planos": planos,
            "historicos": historicos,
            "evento_form": evento_form,
        },
    )


@login_required
def planos_teste_chamado(request, codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    item = get_object_or_404(
        chamado.objects.select_related("grupo"),
        pk=codigo,
        grupo__time=profile.time,
    )
    form = PlanoTesteForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        plano = form.save(commit=False)
        plano.codigo = uuid.uuid4().hex
        plano.chamado = item
        plano.criado_por = profile
        plano.time = item.grupo.time
        plano.save()
        messages.success(request, "Plano criado. Inclua os casos de teste.")
        return redirect("casos_teste", plano_codigo=plano.pk)

    planos = (
        item.planos_teste.order_by("nome")
        .prefetch_related("casos_teste")
    )
    return render(
        request,
        "chamado/planoteste.html",
        {"form": form, "chamado": item, "planos": planos, "editando": False},
    )


@login_required
@require_http_methods(["GET", "POST"])
def editar_plano_teste(request, plano_codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    plano = get_object_or_404(
        planoteste.objects.select_related("chamado", "chamado__grupo"),
        pk=plano_codigo,
        chamado__grupo__time=profile.time,
    )
    form = PlanoTesteForm(request.POST or None, instance=plano)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Plano de teste atualizado.")
        return redirect(
            "planos_teste_chamado",
            codigo=plano.chamado_id,
        )

    planos = (
        plano.chamado.planos_teste.order_by("nome")
        .prefetch_related("casos_teste")
    )
    return render(
        request,
        "chamado/planoteste.html",
        {
            "form": form,
            "chamado": plano.chamado,
            "planos": planos,
            "plano": plano,
            "editando": True,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def excluir_plano_teste(request, plano_codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    plano = get_object_or_404(
        planoteste.objects.select_related("chamado", "chamado__grupo"),
        pk=plano_codigo,
        chamado__grupo__time=profile.time,
    )
    planos_url = reverse(
        "planos_teste_chamado",
        kwargs={"codigo": plano.chamado_id},
    )
    if request.method == "POST":
        nome = plano.nome
        codigo_chamado = plano.chamado_id
        with transaction.atomic():
            _agendar_exclusao_arquivos_evidencia(
                evidencia.objects.filter(
                    caso_teste__plano_teste=plano
                )
            )
            plano.delete()
        messages.success(
            request,
            f'Plano "{nome}" e seus casos de teste foram excluídos.',
        )
        return redirect(
            "planos_teste_chamado",
            codigo=codigo_chamado,
        )

    return render(
        request,
        "cadastros/confirmar_exclusao.html",
        {
            "registro": plano,
            "nome_registro": plano.nome,
            "titulo_confirmacao": "Excluir plano de teste",
            "aviso_exclusao": (
                "Esta ação é permanente e também excluirá todos os casos de "
                "teste e evidências vinculados a este plano."
            ),
            "texto_botao_exclusao": "Excluir plano permanentemente",
            "voltar_url": planos_url,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def excluir_caso_teste(request, plano_codigo, caso_codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    plano = get_object_or_404(
        planoteste.objects.select_related("chamado", "chamado__grupo"),
        pk=plano_codigo,
        chamado__grupo__time=profile.time,
    )
    caso = get_object_or_404(
        casoteste,
        pk=caso_codigo,
        plano_teste=plano,
    )
    if request.method == "POST":
        nome = caso.nome
        with transaction.atomic():
            _agendar_exclusao_arquivos_evidencia(
                evidencia.objects.filter(caso_teste=caso)
            )
            caso.delete()
        messages.success(
            request,
            f'Caso de teste "{nome}" e suas evidências foram excluídos.',
        )
        return redirect("casos_teste", plano_codigo=plano.pk)

    return render(
        request,
        "cadastros/confirmar_exclusao.html",
        {
            "registro": caso,
            "nome_registro": caso.nome,
            "titulo_confirmacao": "Excluir caso de teste",
            "aviso_exclusao": (
                "Esta ação é permanente e também excluirá as evidências "
                "anexadas a este caso."
            ),
            "texto_botao_exclusao": "Excluir caso permanentemente",
            "voltar_url": reverse(
                "casos_teste",
                kwargs={"plano_codigo": plano.pk},
            ),
        },
    )


def _agendar_exclusao_arquivos_evidencia(evidencias):
    arquivos = []
    for item in evidencias:
        for campo in (item.arquivo, item.imagem):
            if campo and campo.name:
                arquivos.append((campo.storage, campo.name))

    if not arquivos:
        return

    def excluir_arquivos():
        for storage, nome in arquivos:
            storage.delete(nome)

    transaction.on_commit(excluir_arquivos)


@login_required
def casos_teste(request, plano_codigo, caso_codigo=None):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    plano = get_object_or_404(
        planoteste.objects.select_related("chamado", "chamado__grupo"),
        pk=plano_codigo,
        chamado__grupo__time=profile.time,
    )
    caso = None
    if caso_codigo is not None:
        caso = get_object_or_404(casoteste, pk=caso_codigo, plano_teste=plano)

    active_tab = request.GET.get("aba", "casos")
    if caso is not None or request.method == "POST":
        active_tab = "novo"
    elif active_tab not in {"casos", "novo"}:
        active_tab = "casos"

    form = CasoTesteForm(request.POST or None, instance=caso)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        if caso is None:
            item.codigo = uuid.uuid4().hex
            item.plano_teste = plano
            item.criado_por = profile
        item.save()
        messages.success(
            request,
            (
                "Caso de teste atualizado."
                if caso is not None
                else "Caso de teste criado."
            ),
        )
        return redirect("casos_teste", plano_codigo=plano.pk)

    casos = _casos_com_form_evidencia(plano)
    return render(
        request,
        "chamado/casoteste.html",
        {
            "form": form,
            "plano": plano,
            "casos": casos,
            "caso": caso,
            "editando": caso is not None,
            "active_tab": active_tab,
        },
    )


@login_required
@require_POST
def registrar_execucao_teste(request, plano_codigo, caso_codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    plano = get_object_or_404(
        planoteste.objects.select_related(
            "chamado",
            "chamado__grupo",
            "chamado__versao",
            "chamado__build",
        ),
        pk=plano_codigo,
        chamado__grupo__time=profile.time,
    )
    caso = get_object_or_404(
        casoteste,
        pk=caso_codigo,
        plano_teste=plano,
    )
    versao_chamado = plano.chamado.versao
    if versao_chamado is None:
        messages.error(
            request,
            "Associe uma versão ao chamado antes de registrar um resultado por build.",
        )
        return redirect("casos_teste", plano_codigo=plano.pk)

    build_chamado = plano.chamado.build
    if build_chamado is None:
        messages.error(
            request,
            "Associe um build ao chamado antes de registrar resultados de teste.",
        )
        return redirect("casos_teste", plano_codigo=plano.pk)

    form = ExecucaoTesteForm(
        request.POST,
        build_atribuido=build_chamado,
        prefix=f"execucao-{caso.pk}",
    )
    if form.is_valid():
        build_selecionado = form.cleaned_data["build"]
        valores_execucao = {
            "executado_por": profile,
            "status": form.cleaned_data["status"],
            "resultado_obtido": form.cleaned_data["resultado_obtido"],
            "observacao": form.cleaned_data["observacao"],
        }
        with transaction.atomic():
            execucao, criada = ExecucaoTeste.objects.get_or_create(
                caso_teste=caso,
                build=build_selecionado,
                defaults={
                    "codigo": uuid.uuid4().hex,
                    **valores_execucao,
                },
            )
            if not criada:
                for campo, valor in valores_execucao.items():
                    setattr(execucao, campo, valor)
                execucao.save()

            caso.status = execucao.status
            caso.resultado_obtido = execucao.resultado_obtido
            caso.observacao = execucao.observacao
            caso.save(
                update_fields=["status", "resultado_obtido", "observacao"]
            )

            if execucao.status == casoteste.STATUS_REPROVADO:
                chamado_vinculado = plano.chamado
                status_anterior = chamado_vinculado.get_status_display()
                mudou_status = (
                    chamado_vinculado.status != chamado.STATUS_RETORNO
                )
                if mudou_status:
                    chamado_vinculado.status = chamado.STATUS_RETORNO
                    chamado_vinculado.data_conclusao = None
                    chamado_vinculado.save(
                        update_fields=["status", "data_conclusao"]
                    )
                historico.objects.create(
                    codigo=uuid.uuid4().hex,
                    chamado=chamado_vinculado,
                    descricao_alteracao=(
                        (
                            f"Situação: de '{status_anterior}' para 'Retorno'. "
                            if mudou_status
                            else ""
                        )
                        + f"Caso '{caso.nome}' reprovado no build "
                        + f"'{build_selecionado.nome}'. "
                        + f"Justificativa: {execucao.observacao}"
                    ),
                )

        messages.success(
            request,
            (
                f"Resultado de '{caso.nome}' registrado no build "
                f"'{build_selecionado.nome}'."
            ),
        )
        return redirect("casos_teste", plano_codigo=plano.pk)

    casos = _casos_com_form_evidencia(
        plano,
        execucao_erro=caso.pk,
        execucao_form_erro=form,
    )
    return render(
        request,
        "chamado/casoteste.html",
        {
            "form": CasoTesteForm(),
            "plano": plano,
            "casos": casos,
            "caso": None,
            "editando": False,
            "active_tab": "casos",
        },
    )


def _casos_com_form_evidencia(
    plano,
    caso_erro=None,
    form_erro=None,
    execucao_erro=None,
    execucao_form_erro=None,
):
    build_chamado = plano.chamado.build
    casos = list(
        plano.casos_teste.order_by("nome").prefetch_related(
            "evidencias",
            "execucoes__build",
            "execucoes__executado_por",
        )
    )
    for item in casos:
        if item.pk == caso_erro:
            item.evidencia_form = form_erro
        else:
            item.evidencia_form = EvidenciaTesteForm(
                prefix=f"evidencia-{item.pk}"
            )
        item.execucoes_registradas = list(item.execucoes.all())
        if build_chamado is not None:
            item.execucao_form = (
                execucao_form_erro
                if item.pk == execucao_erro
                else ExecucaoTesteForm(
                    build_atribuido=build_chamado,
                    prefix=f"execucao-{item.pk}",
                )
            )
    return casos


@login_required
@require_POST
def adicionar_evidencia_teste(request, plano_codigo, caso_codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    plano = get_object_or_404(
        planoteste.objects.select_related("chamado__grupo"),
        pk=plano_codigo,
        chamado__grupo__time=profile.time,
    )
    caso = get_object_or_404(casoteste, pk=caso_codigo, plano_teste=plano)
    form = EvidenciaTesteForm(
        request.POST,
        request.FILES,
        prefix=f"evidencia-{caso.pk}",
    )
    if form.is_valid():
        arquivos = form.cleaned_data["arquivo"]
        with transaction.atomic():
            for arquivo in arquivos:
                evidencia.objects.create(
                    codigo=uuid.uuid4().hex,
                    caso_teste=caso,
                    criado_por=profile,
                    arquivo=arquivo,
                    descricao=form.cleaned_data["descricao"],
                )
        if len(arquivos) == 1:
            messages.success(request, "Evidência adicionada ao caso de teste.")
        else:
            messages.success(
                request,
                f"{len(arquivos)} evidências adicionadas ao caso de teste.",
            )
        return redirect("casos_teste", plano_codigo=plano.pk)

    casos = _casos_com_form_evidencia(plano, caso.pk, form)
    return render(
        request,
        "chamado/casoteste.html",
        {
            "form": CasoTesteForm(),
            "plano": plano,
            "casos": casos,
            "caso": None,
            "editando": False,
            "active_tab": "casos",
        },
    )


@login_required
def baixar_evidencia_teste(request, plano_codigo, caso_codigo, evidencia_codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    arquivo_evidencia = get_object_or_404(
        evidencia.objects.select_related(
            "caso_teste__plano_teste__chamado__grupo"
        ),
        pk=evidencia_codigo,
        caso_teste__pk=caso_codigo,
        caso_teste__plano_teste__pk=plano_codigo,
        caso_teste__plano_teste__chamado__grupo__time=profile.time,
    )
    exibir_no_navegador = request.GET.get("inline") == "1"
    campo_arquivo = (
        arquivo_evidencia.imagem
        if exibir_no_navegador and arquivo_evidencia.imagem
        else arquivo_evidencia.arquivo
    )
    if exibir_no_navegador and not arquivo_evidencia.eh_imagem:
        raise Http404("O arquivo não é uma imagem.")

    try:
        arquivo = campo_arquivo.open("rb")
    except FileNotFoundError as error:
        raise Http404("O arquivo de evidência não foi encontrado.") from error

    return FileResponse(
        arquivo,
        as_attachment=not exibir_no_navegador,
        filename=Path(campo_arquivo.name).name,
    )


@login_required
@require_http_methods(["GET", "POST"])
def excluir_evidencia_teste(request, plano_codigo, caso_codigo, evidencia_codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    arquivo_evidencia = get_object_or_404(
        evidencia.objects.select_related(
            "caso_teste__plano_teste__chamado__grupo"
        ),
        pk=evidencia_codigo,
        caso_teste__pk=caso_codigo,
        caso_teste__plano_teste__pk=plano_codigo,
        caso_teste__plano_teste__chamado__grupo__time=profile.time,
    )
    casos_url = reverse(
        "casos_teste",
        kwargs={"plano_codigo": plano_codigo},
    )
    if request.method == "POST":
        descricao = arquivo_evidencia.descricao
        with transaction.atomic():
            _agendar_exclusao_arquivos_evidencia(
                evidencia.objects.filter(pk=arquivo_evidencia.pk)
            )
            arquivo_evidencia.delete()
        messages.success(
            request,
            f'Evidência "{descricao}" e seu arquivo foram excluídos.',
        )
        return redirect("casos_teste", plano_codigo=plano_codigo)

    eh_imagem = arquivo_evidencia.eh_imagem
    return render(
        request,
        "cadastros/confirmar_exclusao.html",
        {
            "registro": arquivo_evidencia,
            "nome_registro": arquivo_evidencia.descricao,
            "titulo_confirmacao": (
                "Excluir imagem anexada" if eh_imagem else "Excluir evidência"
            ),
            "aviso_exclusao": (
                "Esta ação é permanente e também excluirá o arquivo anexado."
            ),
            "texto_botao_exclusao": (
                "Excluir imagem permanentemente"
                if eh_imagem
                else "Excluir evidência permanentemente"
            ),
            "voltar_url": casos_url,
        },
    )


def _gerenciar_cadastro(
    request,
    model,
    form_class,
    template_name,
    route_name,
    success_message,
    codigo=None,
    related=(),
):
    registro = get_object_or_404(model, pk=codigo) if codigo is not None else None
    form = form_class(request.POST or None, instance=registro)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        if registro is None:
            item.codigo = uuid.uuid4().hex
        item.save()
        messages.success(request, success_message)
        return redirect(route_name)

    registros = model.objects.order_by("nome").select_related(*related)
    return render(
        request,
        template_name,
        {
            "form": form,
            "registros": registros,
            "registro": registro,
            "editando": registro is not None,
            "pode_gerenciar": True,
        },
    )


def _confirmar_exclusao(
    request,
    model,
    route_name,
    success_message,
    codigo,
    aviso_exclusao=None,
):
    registro = get_object_or_404(model, pk=codigo)
    if request.method == "POST":
        registro.delete()
        messages.success(request, success_message)
        return redirect(route_name)

    return render(
        request,
        "cadastros/confirmar_exclusao.html",
        {
            "registro": registro,
            "voltar_url": reverse(route_name),
            "aviso_exclusao": aviso_exclusao,
        },
    )


@login_required
def editar_time(request, codigo):
    return _gerenciar_cadastro(
        request,
        Time,
        TimeForm,
        "cadastros/time.html",
        "cadastro_time",
        "Time salvo com sucesso.",
        codigo=codigo,
    )


@login_required
def excluir_time(request, codigo):
    return _confirmar_exclusao(
        request,
        Time,
        "cadastro_time",
        "Time e seus registros vinculados foram excluídos.",
        codigo,
    )


@login_required
def cadastro_projeto(request):
    return _gerenciar_cadastro(
        request,
        projeto,
        ProjetoForm,
        "cadastros/projeto.html",
        "cadastro_projeto",
        "Projeto salvo com sucesso.",
    )


@login_required
def editar_projeto(request, codigo):
    return _gerenciar_cadastro(
        request,
        projeto,
        ProjetoForm,
        "cadastros/projeto.html",
        "cadastro_projeto",
        "Projeto salvo com sucesso.",
        codigo=codigo,
    )


@login_required
def excluir_projeto(request, codigo):
    return _confirmar_exclusao(
        request,
        projeto,
        "cadastro_projeto",
        "Projeto e chamados vinculados foram excluídos.",
        codigo,
        aviso_exclusao=(
            "Esta ação é permanente. Todos os chamados vinculados a este projeto "
            "também serão excluídos."
        ),
    )


@login_required
def cadastro_modulo(request):
    return _gerenciar_cadastro(
        request,
        module,
        ModuloForm,
        "cadastros/modulo.html",
        "cadastro_modulo",
        "Módulo salvo com sucesso.",
        related=("time",),
    )


@login_required
def editar_modulo(request, codigo):
    return _gerenciar_cadastro(
        request,
        module,
        ModuloForm,
        "cadastros/modulo.html",
        "cadastro_modulo",
        "Módulo salvo com sucesso.",
        codigo=codigo,
        related=("time",),
    )


@login_required
def excluir_modulo(request, codigo):
    return _confirmar_exclusao(
        request,
        module,
        "cadastro_modulo",
        "Módulo e seus registros vinculados foram excluídos.",
        codigo,
    )


@login_required
def cadastro_versao(request):
    return _gerenciar_cadastro(
        request,
        versao,
        VersaoForm,
        "cadastros/versão.html",
        "cadastro_versao",
        "Versão salva com sucesso.",
        related=("time",),
    )


@login_required
def editar_versao(request, codigo):
    return _gerenciar_cadastro(
        request,
        versao,
        VersaoForm,
        "cadastros/versão.html",
        "cadastro_versao",
        "Versão salva com sucesso.",
        codigo=codigo,
        related=("time",),
    )


@login_required
@require_http_methods(["GET", "POST"])
def gerenciar_builds(request, versao_codigo, build_codigo=None):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    versao_item = get_object_or_404(
        versao,
        pk=versao_codigo,
        time=profile.time,
    )
    registro = None
    if build_codigo is not None:
        registro = get_object_or_404(
            build,
            pk=build_codigo,
            versao=versao_item,
        )

    form = BuildForm(
        request.POST or None,
        instance=registro,
        versao=versao_item,
    )
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        if registro is None:
            item.codigo = uuid.uuid4().hex
        item.versao = versao_item
        item.save()
        messages.success(
            request,
            (
                "Build atualizado."
                if registro is not None
                else "Build cadastrado para a versão."
            ),
        )
        return redirect("gerenciar_builds", versao_codigo=versao_item.pk)

    return render(
        request,
        "cadastros/build.html",
        {
            "form": form,
            "versao": versao_item,
            "builds": versao_item.builds.prefetch_related("chamados").all(),
            "build": registro,
            "editando": registro is not None,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def excluir_build(request, versao_codigo, build_codigo):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    versao_item = get_object_or_404(
        versao,
        pk=versao_codigo,
        time=profile.time,
    )
    item = get_object_or_404(
        build,
        pk=build_codigo,
        versao=versao_item,
    )
    builds_url = reverse(
        "gerenciar_builds",
        kwargs={"versao_codigo": versao_item.pk},
    )
    if request.method == "POST":
        nome = item.nome
        item.delete()
        messages.success(
            request,
            (
                f"Build '{nome}' e seus resultados foram excluídos; "
                "os chamados vinculados ficaram sem build."
            ),
        )
        return redirect("gerenciar_builds", versao_codigo=versao_item.pk)

    return render(
        request,
        "cadastros/confirmar_exclusao.html",
        {
            "registro": item,
            "nome_registro": f"{versao_item.nome} — {item.nome}",
            "titulo_confirmacao": "Excluir build",
            "aviso_exclusao": (
                "Esta ação é permanente e excluirá os resultados registrados "
                "para este build. Os chamados vinculados permanecerão "
                "cadastrados, mas ficarão sem build associado."
            ),
            "texto_botao_exclusao": "Excluir build permanentemente",
            "voltar_url": builds_url,
        },
    )


@login_required
def excluir_versao(request, codigo):
    return _confirmar_exclusao(
        request,
        versao,
        "cadastro_versao",
        "Versão e chamados vinculados foram excluídos.",
        codigo,
        aviso_exclusao=(
            "Esta ação é permanente. Todos os chamados vinculados a esta versão "
            "e todos os builds com seus resultados de teste também serão excluídos."
        ),
    )


@login_required
def cadastro_classificacao(request):
    return _gerenciar_cadastro(
        request,
        grupo,
        ClassificacaoForm,
        "cadastros/grupo.html",
        "cadastro_classificacao",
        "Grupo salvo com sucesso.",
        related=("time",),
    )


@login_required
def editar_classificacao(request, codigo):
    return _gerenciar_cadastro(
        request,
        grupo,
        ClassificacaoForm,
        "cadastros/grupo.html",
        "cadastro_classificacao",
        "Grupo salvo com sucesso.",
        codigo=codigo,
        related=("time",),
    )


@login_required
def excluir_classificacao(request, codigo):
    return _confirmar_exclusao(
        request,
        grupo,
        "cadastro_classificacao",
        "Grupo e seus registros vinculados foram excluídos.",
        codigo,
    )


@login_required
def cadastro_acao(request):
    return _gerenciar_cadastro(
        request,
        acao,
        AcaoForm,
        "cadastros/acao.html",
        "cadastro_acao",
        "Ação salva com sucesso.",
    )


@login_required
def editar_acao(request, codigo):
    return _gerenciar_cadastro(
        request,
        acao,
        AcaoForm,
        "cadastros/acao.html",
        "cadastro_acao",
        "Ação salva com sucesso.",
        codigo=codigo,
    )


@login_required
def excluir_acao(request, codigo):
    return _confirmar_exclusao(
        request,
        acao,
        "cadastro_acao",
        "Ação e seus registros vinculados foram excluídos.",
        codigo,
    )


@login_required
def cadastro_subgrupo(request):
    return _gerenciar_cadastro(
        request,
        subgrupo,
        SubgrupoForm,
        "cadastros/subgrupo.html",
        "cadastro_subgrupo",
        "Subgrupo salvo com sucesso.",
        related=("grupo",),
    )


@login_required
def editar_subgrupo(request, codigo):
    return _gerenciar_cadastro(
        request,
        subgrupo,
        SubgrupoForm,
        "cadastros/subgrupo.html",
        "cadastro_subgrupo",
        "Subgrupo salvo com sucesso.",
        codigo=codigo,
        related=("grupo",),
    )


@login_required
def excluir_subgrupo(request, codigo):
    return _confirmar_exclusao(
        request,
        subgrupo,
        "cadastro_subgrupo",
        "Subgrupo e seus registros vinculados foram excluídos.",
        codigo,
    )


@login_required
def home(request):
    profile = _perfil_usuario(request)
    context = {
        "profile": profile,
        "release": None,
        "days_until_release": None,
        "days_since_release": None,
        "release_progress": 0,
        "release_test_progress": 0,
        "latest_build": None,
        "coverage_percent": 0,
        "chamados_com_casos": 0,
        "total_chamados": 0,
        "total_casos": 0,
        "casos_aprovados": 0,
        "casos_reprovados": 0,
        "casos_pendentes": 0,
        "execution_breakdown": [],
        "status_breakdown": [],
        "priority_breakdown": [],
        "activity_trend": [],
        "recent_chamados": [],
        "recent_comments": [],
        "recent_events": [],
    }

    if profile is None:
        return render(request, "dashbord.html", context)

    chamados_do_time = chamado.objects.filter(grupo__time=profile.time)
    total_chamados = chamados_do_time.count()
    chamados_por_status = {
        item["status"]: item["total"]
        for item in chamados_do_time.values("status").annotate(total=Count("pk"))
    }
    context["total_chamados"] = total_chamados
    context["status_breakdown"] = [
        {
            "valor": valor,
            "nome": nome,
            "total": chamados_por_status.get(valor, 0),
            "percentual": round(
                chamados_por_status.get(valor, 0) * 100 / total_chamados
            )
            if total_chamados
            else 0,
        }
        for valor, nome in chamado.status_choices
    ]

    chamados_por_prioridade = {
        item["prioridade"]: item["total"]
        for item in chamados_do_time.values("prioridade").annotate(total=Count("pk"))
    }
    context["priority_breakdown"] = [
        {
            "valor": valor,
            "nome": nome,
            "total": chamados_por_prioridade.get(valor, 0),
            "percentual": round(
                chamados_por_prioridade.get(valor, 0) * 100 / total_chamados
            )
            if total_chamados
            else 0,
        }
        for valor, nome in chamado.prioridade_choices
    ]

    casos_do_time = casoteste.objects.filter(
        plano_teste__chamado__grupo__time=profile.time
    )
    total_casos = casos_do_time.count()
    casos_aprovados = casos_do_time.filter(
        status=casoteste.STATUS_APROVADO
    ).count()
    casos_com_ressalvas = casos_do_time.filter(
        status=casoteste.STATUS_APROVADO_COM_RESSALVAS
    ).count()
    casos_reprovados = casos_do_time.filter(
        status=casoteste.STATUS_REPROVADO
    ).count()
    casos_pendentes = casos_do_time.filter(
        status=casoteste.STATUS_PENDENTE
    ).count()
    context.update(
        {
            "total_casos": total_casos,
            "casos_aprovados": casos_aprovados,
            "casos_com_ressalvas": casos_com_ressalvas,
            "casos_reprovados": casos_reprovados,
            "casos_pendentes": casos_pendentes,
        }
    )
    context["execution_breakdown"] = [
        {
            "label": label,
            "total": total,
            "percentual": round(total * 100 / total_casos) if total_casos else 0,
            "css_class": css_class,
        }
        for label, total, css_class in (
            ("Aprovados", casos_aprovados, "passed"),
            ("Com ressalvas", casos_com_ressalvas, "reservations"),
            ("Reprovados", casos_reprovados, "failed"),
            ("Pendentes", casos_pendentes, "pending"),
        )
    ]

    chamados_com_casos = chamados_do_time.filter(
        planos_teste__casos_teste__isnull=False
    ).distinct().count()
    context["chamados_com_casos"] = chamados_com_casos
    context["coverage_percent"] = (
        round(chamados_com_casos * 100 / total_chamados)
        if total_chamados
        else 0
    )

    release = (
        versao.objects.filter(time=profile.time)
        .order_by("-data_lancamento", "nome")
        .first()
    )
    if release is not None:
        days_until_release = (
            timezone.localdate(release.data_lancamento) - timezone.localdate()
        ).days
        chamados_da_versao = chamados_do_time.filter(versao=release)
        total_chamados_da_versao = chamados_da_versao.count()
        chamados_concluidos_da_versao = chamados_da_versao.filter(status=4).count()
        casos_da_versao = casos_do_time.filter(
            plano_teste__chamado__versao=release
        )
        build_atual = release.builds.first()
        if build_atual is not None:
            casos_do_build_atual = casos_da_versao.filter(
                plano_teste__chamado__build=build_atual
            )
            total_casos_da_versao = casos_do_build_atual.count()
            casos_aprovados_da_versao = ExecucaoTeste.objects.filter(
                build=build_atual,
                caso_teste__in=casos_do_build_atual,
                status=casoteste.STATUS_APROVADO,
            ).count()
        else:
            total_casos_da_versao = casos_da_versao.count()
            casos_aprovados_da_versao = casos_da_versao.filter(
                status=casoteste.STATUS_APROVADO
            ).count()
        context.update(
            {
                "release": release,
                "latest_build": build_atual,
                "days_until_release": days_until_release,
                "days_since_release": abs(days_until_release),
                "release_progress": round(
                    chamados_concluidos_da_versao * 100 / total_chamados_da_versao
                )
                if total_chamados_da_versao
                else 0,
                "release_test_progress": round(
                    casos_aprovados_da_versao * 100 / total_casos_da_versao
                )
                if total_casos_da_versao
                else 0,
            }
        )

    today = timezone.localdate()
    first_day = today - timedelta(days=6)
    events_by_day = {
        item["day"]: item["total"]
        for item in historico.objects.filter(
            chamado__grupo__time=profile.time,
            data_alteracao__date__gte=first_day,
            data_alteracao__date__lte=today,
        )
        .annotate(day=TruncDate("data_alteracao"))
        .values("day")
        .annotate(total=Count("pk"))
    }
    max_daily_events = max(events_by_day.values(), default=0)
    weekday_labels = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")
    context["activity_trend"] = [
        {
            "label": weekday_labels[day.weekday()],
            "date": day.strftime("%d/%m"),
            "total": events_by_day.get(day, 0),
            "height": round(events_by_day.get(day, 0) * 100 / max_daily_events)
            if max_daily_events
            else 0,
        }
        for day in (first_day + timedelta(days=index) for index in range(7))
    ]

    context["recent_chamados"] = (
        chamados_do_time.select_related("grupo", "atribuido_para")
        .order_by("-data_criacao")[:4]
    )
    context["recent_comments"] = (
        comentario.objects.filter(chamado__grupo__time=profile.time)
        .select_related("criado_por", "chamado")
        .order_by("-data_criacao")[:5]
    )
    context["recent_events"] = (
        historico.objects.filter(chamado__grupo__time=profile.time)
        .select_related("chamado")
        .order_by("-data_alteracao", "-codigo")[:5]
    )
    return render(request, "dashbord.html", context)

@login_required
def relatorio_qualidade_versao(request):
    profile = _perfil_usuario(request)
    if profile is None:
        return _sem_perfil(request)

    versoes = list(
        versao.objects.filter(time=profile.time).order_by(
            "-data_lancamento",
            "nome",
        )
    )
    versao_selecionada = None
    versao_id = request.GET.get("versao", "")
    versao_invalida = False
    if versao_id:
        versao_selecionada = next(
            (item for item in versoes if item.pk == versao_id),
            None,
        )
        versao_invalida = versao_selecionada is None
    elif versoes:
        versao_selecionada = versoes[0]

    builds = (
        list(versao_selecionada.builds.all())
        if versao_selecionada is not None
        else []
    )
    build_id = request.GET.get("build", "")
    build_selecionado = None
    build_invalido = False
    if build_id:
        build_selecionado = next(
            (item for item in builds if item.pk == build_id),
            None,
        )
        build_invalido = build_selecionado is None
    elif builds:
        build_selecionado = builds[0]

    totais_chamados = {}
    chamados = []
    casos = []
    contagem_resultados = {
        valor: 0 for valor, _ in casoteste.status_choices
    }
    execucoes_registradas = 0
    taxa_execucao = 0
    taxa_aprovacao_plena = 0

    if versao_selecionada is not None:
        chamados_da_versao = chamado.objects.filter(
            grupo__time=profile.time,
            versao=versao_selecionada,
        )
        chamados_do_build = chamados_da_versao.none()
        if build_selecionado is not None:
            chamados_do_build = chamados_da_versao.filter(
                build=build_selecionado,
            )
        totais_chamados = {
            item["status"]: item["total"]
            for item in chamados_do_build.values("status").annotate(
                total=Count("pk")
            )
        }
        chamados = list(
            chamados_do_build.select_related(
                "atribuido_para",
                "build",
            ).order_by("titulo")
        )
        if build_selecionado is not None:
            casos = list(
                casoteste.objects.filter(
                    plano_teste__chamado__grupo__time=profile.time,
                    plano_teste__chamado__versao=versao_selecionada,
                    plano_teste__chamado__build=build_selecionado,
                )
                .select_related("plano_teste", "plano_teste__chamado")
                .prefetch_related("evidencias")
                .order_by(
                    "plano_teste__chamado__titulo",
                    "plano_teste__nome",
                    "nome",
                )
            )

    if build_selecionado is not None:
        execucoes_por_caso = {
            item.caso_teste_id: item
            for item in ExecucaoTeste.objects.filter(
                build=build_selecionado,
                caso_teste__in=casos,
            ).select_related("executado_por")
        }
        rotulos_resultados = dict(casoteste.status_choices)
        classes_resultados = {
            casoteste.STATUS_PENDENTE: "pending",
            casoteste.STATUS_APROVADO: "passed",
            casoteste.STATUS_APROVADO_COM_RESSALVAS: "reservations",
            casoteste.STATUS_REPROVADO: "failed",
        }
        for caso in casos:
            execucao = execucoes_por_caso.get(caso.pk)
            status = (
                execucao.status
                if execucao is not None
                else casoteste.STATUS_PENDENTE
            )
            caso.execucao_build = execucao
            caso.status_build = status
            caso.status_build_label = rotulos_resultados[status]
            caso.status_build_class = classes_resultados[status]
            contagem_resultados[status] += 1
            if status != casoteste.STATUS_PENDENTE:
                execucoes_registradas += 1

        taxa_execucao = (
            round(execucoes_registradas * 100 / len(casos))
            if casos
            else 0
        )
        taxa_aprovacao_plena = (
            round(
                contagem_resultados[casoteste.STATUS_APROVADO]
                * 100
                / execucoes_registradas
            )
            if execucoes_registradas
            else 0
        )

    status_chamados_listados = [
        {
            "nome": nome,
            "total": totais_chamados.get(valor, 0),
        }
        for valor, nome in chamado.status_choices
    ]
    resultados_listados = [
        {
            "valor": valor,
            "nome": nome,
            "total": contagem_resultados[valor],
            "css_class": {
                casoteste.STATUS_PENDENTE: "pending",
                casoteste.STATUS_APROVADO: "passed",
                casoteste.STATUS_APROVADO_COM_RESSALVAS: "reservations",
                casoteste.STATUS_REPROVADO: "failed",
            }[valor],
        }
        for valor, nome in casoteste.status_choices
    ]

    return render(
        request,
        "chamado/qualidade_versao.html",
        {
            "versoes": versoes,
            "versao": versao_selecionada,
            "builds": builds,
            "build": build_selecionado,
            "versao_invalida": versao_invalida,
            "build_invalido": build_invalido,
            "total_chamados": sum(totais_chamados.values()),
            "chamados": chamados,
            "status_chamados": status_chamados_listados,
            "total_casos": len(casos),
            "execucoes_registradas": execucoes_registradas,
            "casos_pendentes": contagem_resultados[
                casoteste.STATUS_PENDENTE
            ],
            "taxa_execucao": taxa_execucao,
            "taxa_aprovacao_plena": taxa_aprovacao_plena,
            "resultados": resultados_listados,
            "casos": casos if build_selecionado is not None else [],
        },
    )
