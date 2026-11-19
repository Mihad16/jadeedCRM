import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../index.css'
import SalesmanApp from './SalesmanApp'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <SalesmanApp />
  </StrictMode>
)
