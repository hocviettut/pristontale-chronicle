#pragma once

#include <windows.h>
#include <stdio.h>

// Set ZEROPT_FRAME_TRACE to a fresh CSV path before launching the client.
// Only the render thread records calls between the start of drawing and Flip.
class FrameTrace
{
	FILE *output = nullptr;
	double millisecondsPerTick = 0;
	LONGLONG previousPresent = 0;
	LONGLONG updateStart = 0;
	LONGLONG drawStart = 0;
	bool foreground = false;
	unsigned frames = 0;

	static LONGLONG now()
	{
		LARGE_INTEGER counter;
		QueryPerformanceCounter(&counter);
		return counter.QuadPart;
	}

public:
	static thread_local FrameTrace *active;
	static const char *renderer;
	const char *screen = nullptr;
	unsigned scenes = 0;
	unsigned retries = 0;

	FrameTrace()
	{
		wchar_t path[MAX_PATH];
		DWORD length = GetEnvironmentVariableW(L"ZEROPT_FRAME_TRACE", path, MAX_PATH);
		LARGE_INTEGER frequency;
		if (!length || length >= MAX_PATH || !QueryPerformanceFrequency(&frequency))
			return;

		if (_wfopen_s(&output, path, L"wx") != 0)
		{
			OutputDebugStringA("Cannot create ZEROPT_FRAME_TRACE file. Use a new path.\n");
			return;
		}
		millisecondsPerTick = 1000.0 / frequency.QuadPart;
		fprintf(output, "screen,foreground,interval_ms,update_ms,draw_ms,flip_ms,begin_scene_calls,blt_retries,renderer\n");
	}

	~FrameTrace()
	{
		if (output)
			fclose(output);
	}

	void beginUpdate()
	{
		active = nullptr;
		if (output)
			updateStart = now();
	}

	void beginDraw(const char *name, HWND window)
	{
		if (!output)
			return;
		foreground = GetForegroundWindow() == window;
		screen = name;
		scenes = retries = 0;
		drawStart = now();
		active = this;
	}

	template<class Device>
	static int present(Device &device)
	{
		if (!active)
			return device.Flip();

		LONGLONG start = now();
		int result = device.Flip();
		active->record(start, now());
		active = nullptr;
		return result;
	}

private:
	void record(LONGLONG flipStart, LONGLONG end)
	{
		double interval = previousPresent ? (end - previousPresent) * millisecondsPerTick : 0;
		previousPresent = end;
		fprintf(output, "%s,%d,%.4f,%.4f,%.4f,%.4f,%u,%u,%s\n", screen, foreground,
			interval, (drawStart - updateStart) * millisecondsPerTick,
			(flipStart - drawStart) * millisecondsPerTick,
			(end - flipStart) * millisecondsPerTick, scenes, retries, renderer);
		if (++frames % 60 == 0)
			fflush(output);
	}
};
