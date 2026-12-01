import mimetypes
from datetime import timedelta

from django.conf import settings
from django.db import models

class Time(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    nome = models.CharField(max_length=100)


    def __str__(self):
        return self.nome

class usuario(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    usuario = models.CharField(max_length=50, unique=True, null=True, blank=True)
    nome = models.CharField(max_length=100)
    sobrenome = models.CharField(max_length=100, null=True, blank=True)
    email = models.EmailField()
    auth_user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='perfil_core',
        null=True,
        blank=True,
    )
    time = models.ForeignKey(Time, on_delete=models.CASCADE, related_name='usuarios')

    def __str__(self):
        return f"Usuario: {self.nome} - {self.email}"

class projeto(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    nome = models.CharField(max_length=100)

    def __str__(self):
        return f"Projeto: {self.nome}"

class module(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    time = models.ForeignKey(Time, on_delete=models.CASCADE, related_name='modules')

    def __str__(self):
        return f"Module: {self.nome} - {self.descricao}"

class acao(models.Model):

    codigo = models.CharField(max_length=150,primary_key=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField()

    def __str__(self):
        return f"Acao: {self.nome} - {self.descricao}"


class grupo(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    time = models.ForeignKey(Time, on_delete=models.CASCADE, related_name='grupos')

    def __str__(self):
        return f"Grupo: {self.nome} - {self.descricao}"

class subgrupo(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    grupo = models.ForeignKey(grupo, on_delete=models.CASCADE, related_name='subgrupos')

    def __str__(self):
        return f"Subgrupo: {self.nome} - {self.descricao}"

class versao(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    data_lancamento = models.DateTimeField()
    time = models.ForeignKey(Time, on_delete=models.CASCADE, related_name='versoes')

    def __str__(self):
        return f"Versao: {self.nome} - {self.descricao}"
    

class build(models.Model):
    codigo = models.CharField(max_length=50, primary_key=True)
    versao = models.ForeignKey(
        versao,
        on_delete=models.CASCADE,
        related_name="builds",
    )
    nome = models.CharField(max_length=100)
    descricao = models.TextField(blank=True, default="")
    data_criacao = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data_criacao", "nome"]
        constraints = [
            models.UniqueConstraint(
                fields=("versao", "nome"),
                name="unique_build_per_version",
            )
        ]

    def __str__(self):
        return f"{self.versao.nome} - {self.nome}"



class chamado(models.Model):

    STATUS_RETORNO = 3
    status_choices = [
        (1, 'Aberto'),
        (2, 'Em Andamento'),
        (STATUS_RETORNO, 'Retorno'),
        (4, 'Concluído'),
        (5, 'Cancelado')
    ]

    prioridade_choices = [
        (1, 'Baixa'),
        (2, 'Média'),
        (3, 'Alta'),
        (4, 'Urgente'),
        (5, 'Imediato')
    ]

    impacto_choices = [
        (1, 'Baixo'),
        (2, 'Médio'),
        (3, 'Alto'),
        (4, 'Crítico')
    ]   

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    titulo = models.CharField(max_length=100)
    descricao = models.TextField()
    status = models.IntegerField(choices=status_choices, default=1)
    projeto = models.ForeignKey(projeto, on_delete=models.CASCADE, related_name='chamados', null=True, blank=True)
    criado_por = models.ForeignKey(usuario, on_delete=models.CASCADE, related_name='chamados_criados')
    atribuido_para = models.ForeignKey(usuario, on_delete=models.CASCADE, related_name='chamados_atribuidos')
    versao = models.ForeignKey(versao, on_delete=models.CASCADE, related_name='chamados', null=True, blank=True)
    build = models.ForeignKey(
        build,
        on_delete=models.SET_NULL,
        related_name="chamados",
        null=True,
        blank=True,
    )
    tempo_estimado = models.DurationField(default=timedelta(0))
    tempo_gasto = models.DurationField(default=timedelta(0))
    tempo_desenvolvimento = models.DurationField(default=timedelta(0))
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_previsao = models.DateTimeField()
    data_conclusao = models.DateTimeField(null=True, blank=True)
    modulo = models.ForeignKey(module, on_delete=models.CASCADE, related_name='chamados', null=True, blank=True)
    grupo = models.ForeignKey(grupo, on_delete=models.CASCADE, related_name='chamados')
    subgrupo = models.ForeignKey(subgrupo, on_delete=models.CASCADE, related_name='chamados')
    acao = models.ForeignKey(acao, on_delete=models.CASCADE, related_name='chamados')
    prioridade = models.IntegerField(choices=prioridade_choices, default=1)
    impacto = models.IntegerField(choices=impacto_choices, default=1)
    chamados_relacionados = models.ManyToManyField('self', blank=True, null=True, related_name='chamados_relacionados')



    def __str__(self):
        return f"Chamado: {self.titulo} - {self.descricao}"

class comentario(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    chamado = models.ForeignKey(chamado, on_delete=models.CASCADE, related_name='comentarios')
    criado_por = models.ForeignKey(usuario, on_delete=models.CASCADE, related_name='comentarios_criados', auto_created=True)

    texto = models.TextField()
    data_criacao = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Comentario for Chamado: {self.chamado.titulo} - {self.texto}"

class historico(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    chamado = models.ForeignKey(chamado, on_delete=models.CASCADE, related_name='historicos')
    data_alteracao = models.DateTimeField(auto_now_add=True)
    descricao_alteracao = models.TextField()

    def __str__(self):
        return f"Historico for Chamado: {self.chamado.titulo} - {self.descricao_alteracao}"


class planoteste(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    chamado = models.ForeignKey(chamado, on_delete=models.CASCADE, related_name='planos_teste')
    criado_por = models.ForeignKey(usuario, on_delete=models.CASCADE, related_name='planos_teste_criados', auto_created=True)

    nome = models.CharField(max_length=100)
    objetivo = models.TextField(blank=True, default="")
    escopo = models.TextField()
    time = models.ForeignKey(Time, on_delete=models.CASCADE, related_name='planos_teste')

    def __str__(self):
        return f"Plano de Teste: {self.nome}"


class casoteste(models.Model):

    STATUS_PENDENTE = "pendente"
    STATUS_APROVADO = "aprovado"
    STATUS_APROVADO_COM_RESSALVAS = "aprovado_com_ressalvas"
    STATUS_REPROVADO = "reprovado"
    status_choices = [
        (STATUS_PENDENTE, "Pendente"),
        (STATUS_APROVADO, "Aprovado"),
        (STATUS_APROVADO_COM_RESSALVAS, "Aprovado com ressalvas"),
        (STATUS_REPROVADO, "Reprovado"),
    ]

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    plano_teste = models.ForeignKey(planoteste, on_delete=models.CASCADE, related_name='casos_teste')
    criado_por = models.ForeignKey(usuario, on_delete=models.CASCADE, related_name='casos_teste_criados', auto_created=True)

    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    resultado_esperado = models.TextField()
    resultado_obtido = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=24,
        choices=status_choices,
        default=STATUS_PENDENTE,
    )
    observacao = models.TextField(blank=True, default="")

    def __str__(self):
        return f"Caso de Teste: {self.nome} - {self.descricao}"


class ExecucaoTeste(models.Model):
    codigo = models.CharField(max_length=50, primary_key=True)
    caso_teste = models.ForeignKey(
        casoteste,
        on_delete=models.CASCADE,
        related_name="execucoes",
    )
    build = models.ForeignKey(
        build,
        on_delete=models.CASCADE,
        related_name="execucoes",
    )
    executado_por = models.ForeignKey(
        usuario,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="execucoes_teste",
    )
    data_execucao = models.DateTimeField(auto_now=True)
    status = models.CharField(
        max_length=24,
        choices=casoteste.status_choices,
        default=casoteste.STATUS_PENDENTE,
    )
    resultado_obtido = models.TextField(blank=True, default="")
    observacao = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-data_execucao"]
        constraints = [
            models.UniqueConstraint(
                fields=("caso_teste", "build"),
                name="unique_case_execution_per_build",
            )
        ]

    def __str__(self):
        return f"{self.caso_teste.nome} - {self.build.nome}"


class evidencia(models.Model):

    codigo = models.CharField(max_length=50, auto_created=True, primary_key=True)
    imagem = models.ImageField(upload_to='evidencias/', null=True, blank=True)
    caso_teste = models.ForeignKey(casoteste, on_delete=models.CASCADE, related_name='evidencias')
    criado_por = models.ForeignKey(usuario, on_delete=models.CASCADE, related_name='evidencias_criadas', auto_created=True)

    arquivo = models.FileField(upload_to='evidencias/')
    descricao = models.TextField()

    @property
    def eh_imagem(self):
        nome_arquivo = self.imagem.name or self.arquivo.name
        tipo_conteudo, _ = mimetypes.guess_type(nome_arquivo)
        return bool(tipo_conteudo and tipo_conteudo.startswith("image/"))

    def __str__(self):
        return f"Evidencia for Caso de Teste: {self.caso_teste.nome} - {self.descricao}"

