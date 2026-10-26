// Genera la evidencia de calidad del frontend en docs/evidencias/frontend_calidad_<fecha>.md:
// lint, tipos, Vitest con cobertura (incluye RNF-02 capa 1), Playwright (flujos) y axe (WCAG 2.1 AA).
// Uso (desde frontend/): npm run evidencias
import { spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'

const hoy = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Lima' })
const ahora = new Date().toLocaleString('es-PE', { timeZone: 'America/Lima' })

function correr(nombre, comando) {
  console.log(`\n▶ ${nombre}: ${comando}`)
  const r = spawnSync(comando, { shell: true, stdio: 'inherit' })
  return { nombre, comando, ok: r.status === 0 }
}

rmSync('e2e-resultados', { recursive: true, force: true })
const pasos = [
  correr('Lint (oxlint + Prettier)', 'npm run lint'),
  correr('Tipos (tsc)', 'npm run typecheck'),
  correr(
    'Vitest + cobertura',
    'npx vitest run --coverage --coverage.reporter=json-summary --coverage.reporter=text-summary --reporter=default --reporter=json --outputFile.json=e2e-resultados/vitest.json',
  ),
  correr('Playwright + axe', 'npx playwright test --project=mocks'),
]

const leer = (ruta) => (existsSync(ruta) ? JSON.parse(readFileSync(ruta, 'utf8')) : null)
const vitest = leer('e2e-resultados/vitest.json')
const cobertura = leer('coverage/coverage-summary.json')?.total
const playwright = leer('e2e-resultados/resultados.json')
const axe = existsSync('e2e-resultados/axe')
  ? readdirSync('e2e-resultados/axe').map((f) => leer(`e2e-resultados/axe/${f}`))
  : []

const pruebasE2e = (playwright?.suites ?? [])
  .flatMap((s) => s.specs ?? [])
  .map((s) => ({ titulo: s.title, ok: s.ok }))
const pct = (m) => (m ? `${m.pct.toFixed(2)} %` : 's/d')
const rnf02 = vitest?.testResults
  ?.find((t) => t.name.replace(/\\/g, '/').endsWith('enmascarado.rnf02.test.ts'))
  ?.assertionResults.map((a) => `- ${a.status === 'passed' ? '✅' : '❌'} ${a.title}`)
  .join('\n')

const md = `# Evidencia de calidad del frontend (${hoy})

- **Generado:** ${ahora} (hora de Lima) con \`npm run evidencias\` en \`frontend/\`.
- **Resultado global:** ${pasos.every((p) => p.ok) ? '✅ todo en verde' : '❌ hay pasos con fallas'}

| Paso | Comando | Resultado |
|---|---|---|
${pasos.map((p) => `| ${p.nombre} | \`${p.comando.split(' --')[0]}\` | ${p.ok ? '✅' : '❌'} |`).join('\n')}

## Pruebas unitarias y de integración (Vitest + MSW)

- Pruebas: **${vitest?.numPassedTests ?? 's/d'} de ${vitest?.numTotalTests ?? 's/d'}** pasan.
- Cobertura: líneas ${pct(cobertura?.lines)}, ramas ${pct(cobertura?.branches)}, funciones ${pct(cobertura?.functions)}, sentencias ${pct(cobertura?.statements)} (meta del proyecto: 80 %).

## RNF-02: capa 1 de enmascarado en la app

Set de RNF-02 del backend (200 mensajes, 391 datos personales), solo con la capa 1:

${rnf02 ?? '- s/d'}

## Flujos e2e (Playwright, Chrome en modo celular Pixel 7, API simulada con MSW)

${pruebasE2e.map((p) => `- ${p.ok ? '✅' : '❌'} ${p.titulo}`).join('\n')}

## Accesibilidad (axe-core, reglas WCAG 2.1 A y AA)

| Pantalla o estado | Reglas evaluadas | Violaciones |
|---|---|---|
${axe
  .sort((a, b) => a.pantalla.localeCompare(b.pantalla))
  .map(
    (a) =>
      `| ${a.pantalla} | ${a.reglas} | ${a.violaciones.length === 0 ? '0 ✅' : a.violaciones.map((v) => `${v.id} (${v.nodos})`).join(', ')} |`,
  )
  .join('\n')}

Total: **${axe.reduce((n, a) => n + a.violaciones.length, 0)} violaciones** en ${axe.length} pantallas y estados.
`

mkdirSync('../docs/evidencias', { recursive: true })
const destino = `../docs/evidencias/frontend_calidad_${hoy}.md`
writeFileSync(destino, md)
console.log(`\nEvidencia escrita en ${destino}`)
process.exit(pasos.every((p) => p.ok) ? 0 : 1)
