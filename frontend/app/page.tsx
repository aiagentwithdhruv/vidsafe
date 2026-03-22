import { redirect } from 'next/navigation'

// Root redirects to dashboard (auth handled client-side)
export default function RootPage() {
  redirect('/dashboard')
}
