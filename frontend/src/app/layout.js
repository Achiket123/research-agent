import './globals.css';

export const metadata = {
  title: 'Market Research Agent Studio',
  description: 'Decoupled Multi-User Chemical & Commodity Market Research Platform',
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="bg-black text-white min-h-screen selection:bg-white selection:text-black font-sans antialiased">
        {children}
      </body>
    </html>
  );
}
