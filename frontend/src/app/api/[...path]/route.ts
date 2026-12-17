import { NextRequest, NextResponse } from 'next/server';

function getBackendUrl(): string {
    const backendUrl = process.env.BACKEND_URL;
    if (!backendUrl) {
        throw new Error('BACKEND_URL environment variable is not configured');
    }
    return backendUrl;
}

async function proxyRequest(
    request: NextRequest,
    context: { params: Promise<{ path: string[] }> }
) {
    const backendUrlBase = getBackendUrl();
    const { path } = await context.params;
    const backendPath = `/api/${path.join('/')}`;
    const search = request.nextUrl.search;
    const backendUrl = `${backendUrlBase}${backendPath}${search}`;

    const headers = new Headers(request.headers);
    headers.delete('host');
    headers.delete('content-length');

    try {
        const body =
            request.method === 'GET' || request.method === 'HEAD' || request.method === 'DELETE'
                ? undefined
                : await request.arrayBuffer();


        const response = await fetch(backendUrl, {
            method: request.method,
            headers,
            body,
            redirect: 'manual',
            cache: 'no-store',
        });

        const responseHeaders = new Headers(response.headers);
        responseHeaders.delete('content-encoding');
        responseHeaders.delete('content-length');
        responseHeaders.delete('transfer-encoding');

        return new NextResponse(response.body, {
            status: response.status,
            statusText: response.statusText,
            headers: responseHeaders,
        });
    } catch (error) {
        console.error('Backend proxy request failed:', {
            method: request.method,
            backendUrl,
            error,
        });
        return NextResponse.json(
            {
                detail: 'Unable to connect to backend service',
            },
            {
                status: 502,
            }
        );
    }
}

export async function GET(
    request: NextRequest,
    context: { params: Promise<{ path: string[] }> }
) {
    return proxyRequest(request, context);
}

export async function POST(
    request: NextRequest,
    context: { params: Promise<{ path: string[] }> }
) {
    return proxyRequest(request, context);
}

export async function PUT(
    request: NextRequest,
    context: { params: Promise<{ path: string[] }> }
) {
    return proxyRequest(request, context);
}

export async function PATCH(
    request: NextRequest,
    context: { params: Promise<{ path: string[] }> }
) {
    return proxyRequest(request, context);
}

export async function DELETE(
    request: NextRequest,
    context: { params: Promise<{ path: string[] }> }
) {
    return proxyRequest(request, context);
}

export async function HEAD(
    request: NextRequest,
    context: { params: Promise<{ path: string[] }> }
) {
    return proxyRequest(request, context);
}