using UnrealBuildTool;

public class Playtester : ModuleRules
{
	public Playtester(ReadOnlyTargetRules Target) : base(Target)
	{
		bUseUnity = false;
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new[]
		{
			"ApplicationCore", "EnhancedInput", "ImageCore", "ImageWrapper", "InputCore", "Networking", "Slate", "SlateCore", "Sockets",
		});
	}
}
