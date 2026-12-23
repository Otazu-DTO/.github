# .github

Repositorio de **ficheros de comunidad por defecto** de la organización
[OTAZU](https://github.com/Otazu-DTO).

GitHub usa estos ficheros en cualquier repositorio de la organización que no
tenga el suyo propio, **incluidos los privados**. Cambiar una plantilla aquí la
cambia en todos los proyectos de golpe.

## Contenido

| Ruta | Para qué sirve |
| ---- | -------------- |
| `profile/README.md` | Portada pública de la organización. |
| `SECURITY.md` | Canal y procedimiento para reportar vulnerabilidades. |
| `CONTRIBUTING.md` | Modelo de ramas, commits y pull requests. |
| `.github/PULL_REQUEST_TEMPLATE.md` | Checklist por defecto de los PR. |
| `.github/ISSUE_TEMPLATE/` | Plantillas de issue (bug, funcionalidad, seguridad). |
| `.github/workflows/backmerge.yml` | Workflow reutilizable de back merge. |
| `scripts/` | Lógica del back merge y sus pruebas. |

## Back merge automático

Tras un hotfix, prepara la PR que lleva `main` a `develop`. **Nunca fusiona**: eso lo
hace una persona, con merge commit.

| Situación | Qué hace |
| --------- | -------- |
| `develop` ya lo tiene todo | Nada. |
| Sin conflictos, o solo la versión del `Makefile` y `CHANGELOG.md` | Abre la PR. Se conserva la versión de `develop` y se añade la sección del hotfix. |
| Cualquier otro conflicto, o `develop` con una versión igual o menor | Falla y explica el motivo en el resumen. |

Para usarlo, un job más en el workflow de despliegue, detrás del que publica la release:

```yaml
  backmerge:
    needs: release
    uses: Otazu-DTO/.github/.github/workflows/backmerge.yml@main
    secrets:
      BACKMERGE_APP_CLIENT_ID: ${{ secrets.BACKMERGE_APP_CLIENT_ID }}
      BACKMERGE_APP_PRIVATE_KEY: ${{ secrets.BACKMERGE_APP_PRIVATE_KEY }}
```

Necesita una GitHub App instalada en el repo, con escritura en *Contents*, *Pull
requests* y *Workflows*.

## Reglas

- El repositorio debe seguir siendo **público**: GitHub solo hereda los
  ficheros de comunidad desde un `.github` público.
- Si un proyecto necesita una plantilla distinta, la define en su propio
  repositorio y esta se ignora para ese proyecto.
- Los cambios se hacen por pull request, como en el resto de repositorios.
- `CODEOWNERS` **no** se hereda: cada repositorio debe tener el suyo.
