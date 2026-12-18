/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/

#pragma once

#include "Commandlets/Commandlet.h"
#include "OCSMotionCommandlet.generated.h"

UCLASS()
class UOCSMotionCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    UOCSMotionCommandlet();
    virtual int32 Main(const FString& Params) override;
};
