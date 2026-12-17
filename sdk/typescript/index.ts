/**
 * @coprime/sdk: typed access to the omni layer ⚡
 *
 *   const coprime = new Coprime({ baseUrl: "http://localhost:3000" });
 *   const { answer } = await coprime.ask(15);
 *
 * the gateway this talks to is landing in a follow-up 🚀
 */
export type Modality = "integer" | "text"; // image, audio and video next

export interface CoprimeOptions {
  baseUrl: string;
  apiKey?: string;
  fetch?: typeof fetch;
}

export interface Answer {
  answer: string;
  provider: string;
  modality: Modality;
}

export class Coprime {
  constructor(private readonly options: CoprimeOptions) {}

  async ask(input: number | string): Promise<Answer> {
    const call = this.options.fetch ?? fetch;
    const response = await call(`${this.options.baseUrl}/v1/ask`, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        ...(this.options.apiKey ? { authorization: `Bearer ${this.options.apiKey}` } : {}),
      },
      body: JSON.stringify({ input }),
    });
    if (!response.ok) throw new Error(`coprime: ${response.status} ${response.statusText}`);
    return (await response.json()) as Answer;
  }

  // TODO: stream(), batch(), agents, React hooks
}
