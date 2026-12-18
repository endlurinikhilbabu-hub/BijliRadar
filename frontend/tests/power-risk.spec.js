import { test, expect } from '@playwright/test'

const API_URL =
  process.env.BIJLIRADAR_API_URL ||
  'https://bsjr6jmkt5.execute-api.ap-south-1.amazonaws.com'

const LOCALITY_ID = 'kadiri-central'

test('B2 Power Risk panel matches the API summary', async ({ page, request }) => {
  // Get the current API summary.
  const response = await request.get(
    `${API_URL}/reports/summary?locality_id=${LOCALITY_ID}`
  )

  expect(response.status()).toBe(200)

  const summary = await response.json()
  const apiCell = summary.grid_cells.find(
    cell => cell.grid_cell === 'B2'
  )

  expect(apiCell, 'B2 must exist in the API summary').toBeTruthy()

  // Open the dashboard and select B2.
  await page.goto('/')

  await page.getByTestId('grid-cell-B2').click()

  const panel = page.getByTestId('power-risk-panel')

  await expect(panel).toBeVisible()

  // Compare API values with the displayed UI values.
  await expect(panel.getByTestId('risk-score')).toHaveText(
    String(apiCell.risk_score)
  )

  await expect(panel.getByTestId('risk-level')).toHaveText(
    `${apiCell.risk_level} risk`
  )

  await expect(panel.getByTestId('risk-confidence')).toHaveText(
    `Evidence confidence: ${apiCell.confidence}`
  )

  console.log('B2 API/UI validation passed:', {
    score: apiCell.risk_score,
    level: apiCell.risk_level,
    confidence: apiCell.confidence,
  })
})
