import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { SourceIntake } from './SourceIntake';
describe('source intake screen',()=>{
 it('renders supported source types and direct text entry',async()=>{
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(JSON.stringify([]),{status:200,headers:{'Content-Type':'application/json'}})));
  const query=new QueryClient({defaultOptions:{queries:{retry:false}}});
  window.history.pushState({},'', '/projects/demo/sources');
  render(<QueryClientProvider client={query}><BrowserRouter><Routes><Route path="/projects/:id/sources" element={<SourceIntake/>}/></Routes></BrowserRouter></QueryClientProvider>);
  expect(await screen.findByText('Upload source files')).toBeTruthy();
  expect(screen.getByText(/TXT, MD, PDF, DOCX/)).toBeTruthy();
  expect(screen.getByText('Add text directly')).toBeTruthy();
  vi.unstubAllGlobals();
 });
});
