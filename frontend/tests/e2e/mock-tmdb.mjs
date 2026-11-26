import { createServer } from "node:http";

const PORT = 5246;

const SHOWS = {
  100: {
    id: 100,
    name: "Show",
    original_name: "Show",
    first_air_date: "2020-01-01",
    overview: "Show overview",
    popularity: 10,
    vote_average: 8.1,
    poster_path: null,
    backdrop_path: null,
    status: "Ended",
    vote_count: 100,
    genres: [{ id: 18, name: "Drama" }],
    networks: [{ id: 1, name: "Mock Network" }],
    number_of_seasons: 1,
    number_of_episodes: 2,
    seasons: [
      {
        id: 1001,
        season_number: 1,
        name: "Season 1",
        overview: "",
        air_date: "2020-01-01",
        poster_path: null,
      },
    ],
    episodes: [
      {
        id: 10001,
        episode_number: 1,
        name: "Pilot",
        overview: "Pilot episode",
        air_date: "2020-01-01",
        runtime: 45,
        still_path: null,
        vote_average: 8.2,
      },
      {
        id: 10002,
        episode_number: 2,
        name: "Second",
        overview: "Second episode",
        air_date: "2020-01-08",
        runtime: 44,
        still_path: null,
        vote_average: 8.0,
      },
    ],
  },
  101: {
    id: 101,
    name: "Second Show",
    original_name: "Second Show",
    first_air_date: "2021-01-01",
    overview: "Second show overview",
    popularity: 8,
    vote_average: 7.8,
    poster_path: null,
    backdrop_path: null,
    status: "Ended",
    vote_count: 50,
    genres: [{ id: 16, name: "Animation" }],
    networks: [{ id: 2, name: "Mock Network 2" }],
    number_of_seasons: 1,
    number_of_episodes: 1,
    seasons: [
      {
        id: 1011,
        season_number: 1,
        name: "Season 1",
        overview: "",
        air_date: "2021-01-01",
        poster_path: null,
      },
    ],
    episodes: [
      {
        id: 10101,
        episode_number: 1,
        name: "Start",
        overview: "Start episode",
        air_date: "2021-01-01",
        runtime: 24,
        still_path: null,
        vote_average: 7.5,
      },
    ],
  },
};

function sendJson(response, status, payload) {
  const body = JSON.stringify(payload);
  response.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "content-length": Buffer.byteLength(body),
  });
  response.end(body);
}

function showForQuery(query) {
  return /second/i.test(query) ? SHOWS[101] : SHOWS[100];
}

const server = createServer((request, response) => {
  const url = new URL(request.url ?? "/", `http://127.0.0.1:${PORT}`);
  const path = url.pathname;

  if (path === "/health") {
    sendJson(response, 200, { ok: true });
    return;
  }

  if (path === "/search/tv") {
    const show = showForQuery(url.searchParams.get("query") ?? "");
    sendJson(response, 200, {
      page: 1,
      total_results: 1,
      total_pages: 1,
      results: [
        {
          id: show.id,
          name: show.name,
          original_name: show.original_name,
          first_air_date: show.first_air_date,
          overview: show.overview,
          popularity: show.popularity,
          vote_average: show.vote_average,
          poster_path: null,
        },
      ],
    });
    return;
  }

  const seasonMatch = path.match(/^\/tv\/(\d+)\/season\/(\d+)$/);
  if (seasonMatch) {
    const show = SHOWS[Number(seasonMatch[1])];
    if (!show) {
      sendJson(response, 404, { status_message: "not found" });
      return;
    }
    sendJson(response, 200, {
      id: show.seasons[0].id,
      season_number: Number(seasonMatch[2]),
      name: show.seasons[0].name,
      episodes: show.episodes,
    });
    return;
  }

  const creditsMatch = path.match(/^\/tv\/(\d+)\/aggregate_credits$/);
  if (creditsMatch) {
    sendJson(response, 200, { cast: [] });
    return;
  }

  const detailMatch = path.match(/^\/tv\/(\d+)$/);
  if (detailMatch) {
    const show = SHOWS[Number(detailMatch[1])];
    if (!show) {
      sendJson(response, 404, { status_message: "not found" });
      return;
    }
    sendJson(response, 200, {
      ...show,
      external_ids: {},
    });
    return;
  }

  sendJson(response, 404, { status_message: "not found" });
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`mock tmdb listening on http://127.0.0.1:${PORT}`);
});
